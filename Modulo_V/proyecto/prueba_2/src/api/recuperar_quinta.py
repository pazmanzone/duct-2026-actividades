
#!/usr/bin/env python3
"""
Recuperación de la quinta corrida:
JSON + ID, sin instrucción explícita de no alterar palabras.

Archivo original:
corrida_api_20261207_202927_prompts_json_id.jsonl

Recupera las consultas pendientes sin repetir las exitosas.
"""

import os
import json
import time
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI


# ---------------------------------------------------------
# 1. CONFIGURACIÓN
# ---------------------------------------------------------

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
ARCHIVO_ENV = RAIZ_PROYECTO / ".env"

load_dotenv(dotenv_path=ARCHIVO_ENV)

BASE_URL = os.getenv("CCAD_BASE_URL")
API_KEY = os.getenv("CCAD_API_KEY")

if not BASE_URL or not API_KEY:
    raise ValueError(
        "Falta CCAD_BASE_URL o CCAD_API_KEY en el archivo .env"
    )

cliente = OpenAI(
    base_url=BASE_URL,
    api_key=API_KEY,
    timeout=300.0,
    max_retries=0
)

MODELOS = {
    "gemma4-26b": "vllm/gemma4-26b",
    "qwen4-35b": "vllm/qwen4-35b"
}

CONDICIONES = ["minima", "reglas"]
LOTES = [1, 2, 3, 4]
REPETICIONES = [1, 2, 3]

TEMPERATURA = 0.0
SEMILLA_BASE = 1234

EXTRA = {
    "chat_template_kwargs": {
        "enable_thinking": False
    }
}


# ---------------------------------------------------------
# 2. RUTAS
# ---------------------------------------------------------

CARPETA = Path(__file__).resolve().parents[2]

ARCHIVO_ORIGINAL = (
    CARPETA
    / "outputs"
    / "api"
    / "corrida_05_json_id"
    / "corrida_api_20261207_202927_prompts_json_id.jsonl"
)

CARPETA_PROMPTS = (
    CARPETA / "prompts" / "03_json_id"
)

CARPETA_RESPUESTAS = (
    CARPETA / "outputs" / "api" / "corrida_05_json_id"
)

# Se conserva el archivo histórico de recuperación.
ARCHIVO_SALIDA = (
    CARPETA_RESPUESTAS
    / "recuperacion_quinta_prompts_json_id.jsonl"
)

if not ARCHIVO_ORIGINAL.exists():
    raise FileNotFoundError(
        f"No se encontró el archivo original: {ARCHIVO_ORIGINAL}"
    )

if not ARCHIVO_SALIDA.exists():
    raise FileNotFoundError(
        f"No se encontró la recuperación existente: {ARCHIVO_SALIDA}"
    )

if not CARPETA_PROMPTS.exists():
    raise FileNotFoundError(
        f"No se encontró la carpeta de prompts: {CARPETA_PROMPTS}"
    )

# ---------------------------------------------------------
# 3. IDENTIFICAR CONSULTAS EXITOSAS
# ---------------------------------------------------------

def clave(registro):
    return (
        registro["nombre_modelo"],
        registro["condicion"],
        int(registro["lote"]),
        int(registro["repeticion"])
    )


def cargar_exitosas(ruta):

    exitosas = set()

    if not ruta.exists():
        return exitosas

    with open(ruta, "r", encoding="utf-8") as f:

        for numero, linea in enumerate(f, start=1):

            if not linea.strip():
                continue

            try:
                registro = json.loads(linea)

                if (
                    registro.get("estado") == "exito"
                    and registro.get("respuesta_raw") is not None
                ):
                    exitosas.add(clave(registro))

            except (json.JSONDecodeError, KeyError, ValueError):
                print(
                    f"Advertencia: registro inválido "
                    f"en {ruta.name}, línea {numero}"
                )

    return exitosas


if not ARCHIVO_ORIGINAL.exists():
    raise FileNotFoundError(
        f"No se encontró el archivo original: {ARCHIVO_ORIGINAL}"
    )

exitosas_originales = cargar_exitosas(ARCHIVO_ORIGINAL)
exitosas_recuperadas = cargar_exitosas(ARCHIVO_SALIDA)

exitosas = exitosas_originales | exitosas_recuperadas

if len(exitosas_originales) != 29:
    raise ValueError(
        "El archivo original no contiene exactamente "
        f"29 consultas exitosas. Encontradas: {len(exitosas_originales)}. "
        "Revisá el archivo antes de continuar."
    )


# ---------------------------------------------------------
# 4. CARGAR LOS PROMPTS
# ---------------------------------------------------------

prompts = {}

for condicion in CONDICIONES:

    for lote in LOTES:

        nombre = f"lote{lote}_{condicion}.txt"
        ruta = CARPETA_PROMPTS / nombre

        if not ruta.exists():
            raise FileNotFoundError(
                f"No se encontró el prompt: {ruta}"
            )

        with open(ruta, "r", encoding="utf-8") as f:
            contenido = f.read()

        if not contenido.strip():
            raise ValueError(
                f"El prompt está vacío: {nombre}"
            )

        prompts[(condicion, lote)] = contenido


# ---------------------------------------------------------
# 5. PREPARAR LAS CONSULTAS PENDIENTES
# ---------------------------------------------------------

pendientes = []

for nombre_modelo, identificador_modelo in MODELOS.items():

    for condicion in CONDICIONES:

        for lote in LOTES:

            for repeticion in REPETICIONES:

                identificador = (
                    nombre_modelo,
                    condicion,
                    lote,
                    repeticion
                )

                if identificador not in exitosas:

                    pendientes.append({
                        "nombre_modelo": nombre_modelo,
                        "modelo": identificador_modelo,
                        "condicion": condicion,
                        "lote": lote,
                        "repeticion": repeticion,
                        "semilla": SEMILLA_BASE + repeticion - 1,
                        "prompt": prompts[(condicion, lote)]
                    })


# ---------------------------------------------------------
# 6. MOSTRAR EL DISEÑO Y PEDIR CONFIRMACIÓN
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN DE LA QUINTA CORRIDA")
print("=" * 65)

print("Archivo original:", ARCHIVO_ORIGINAL.name)
print("Consultas exitosas originales:", len(exitosas_originales))
print("Consultas exitosas recuperadas previamente:", len(exitosas_recuperadas))
print("Total de consultas exitosas:", len(exitosas))
print("Consultas pendientes:", len(pendientes))

print("\nArchivo donde se guardarán los resultados:")
print(ARCHIVO_SALIDA)

if not pendientes:
    print("\nNo hay consultas pendientes. Recuperación completa.")
    raise SystemExit

confirmacion = input(
    "\n¿Querés iniciar la recuperación? Escribí SI para continuar: "
)

if confirmacion.strip().upper() != "SI":
    print("\nRecuperación cancelada.")
    raise SystemExit


# ---------------------------------------------------------
# 7. EJECUTAR LAS CONSULTAS PENDIENTES
# ---------------------------------------------------------

run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

exitosas_nuevas = 0
errores = 0

for indice, consulta in enumerate(pendientes, start=1):

    nombre_modelo = consulta["nombre_modelo"]
    identificador_modelo = consulta["modelo"]
    condicion = consulta["condicion"]
    lote = consulta["lote"]
    repeticion = consulta["repeticion"]
    semilla = consulta["semilla"]
    prompt = consulta["prompt"]

    print("\n" + "-" * 65)
    print(
        f"Recuperación {indice}/{len(pendientes)}"
    )
    print("Modelo:", nombre_modelo)
    print("Condición:", condicion)
    print("Lote:", lote)
    print("Repetición:", repeticion)
    print("Semilla:", semilla)

    hora = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    registro = {
        "run_id": run_id,
        "run_id_original": "20261207_202927",
        "hora": hora,
        "tipo_registro": "recuperacion_quinta",
        "modelo": identificador_modelo,
        "nombre_modelo": nombre_modelo,
        "condicion": condicion,
        "lote": lote,
        "repeticion": repeticion,
        "temperatura": TEMPERATURA,
        "semilla": semilla,
        "extra_body": EXTRA,
        "response_format": None,
        "carpeta_prompts": "03_json_id",
        "prompt": prompt,
        "respuesta_raw": None,
        "finish_reason": None,
        "usage": None,
        "estado": None,
        "error": None
    }

    try:

        respuesta = cliente.chat.completions.create(
            model=identificador_modelo,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=TEMPERATURA,
            seed=semilla,
            extra_body=EXTRA
        )

        registro["respuesta_raw"] = (
            respuesta.choices[0].message.content
        )

        registro["finish_reason"] = (
            respuesta.choices[0].finish_reason
        )

        registro["usage"] = (
            respuesta.usage.model_dump()
            if respuesta.usage is not None
            else None
        )

        registro["estado"] = "exito"

        exitosas_nuevas += 1

        print("ESTADO: EXITOSA")
        print(
            "Caracteres recibidos:",
            len(registro["respuesta_raw"] or "")
        )

    except Exception as e:

        registro["estado"] = "error"

        registro["error"] = (
            type(e).__name__ + ": " + str(e)
        )

        errores += 1

        print("ESTADO: ERROR")
        print("Tipo:", type(e).__name__)
        print("Mensaje:", repr(str(e)))

        if hasattr(e, "response") and e.response is not None:
            print("Respuesta del servidor:")
            print(e.response.text)

        if hasattr(e, "body"):
            print("Cuerpo del error:")
            print(e.body)

    # Guardar inmediatamente cada resultado.
    with open(
        ARCHIVO_SALIDA,
        "a",
        encoding="utf-8"
    ) as f:

        f.write(
            json.dumps(registro, ensure_ascii=False) + "\n"
        )

        f.flush()

    time.sleep(3)


# ---------------------------------------------------------
# 8. RESUMEN FINAL
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN FINALIZADA")
print("=" * 65)

print("Consultas procesadas:", len(pendientes))
print("Exitosas en esta recuperación:", exitosas_nuevas)
print("Errores:", errores)

print("\nArchivo generado:")
print(ARCHIVO_SALIDA)

print("\nPara verificar cuántas consultas faltan,")
print("podés volver a ejecutar este mismo script.")
