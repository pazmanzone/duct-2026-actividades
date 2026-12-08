
#!/usr/bin/env python3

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

MAX_INTENTOS = 3
PAUSA_ENTRE_INTENTOS = 15
PAUSA_ENTRE_CONSULTAS = 3


# ---------------------------------------------------------
# 2. RUTAS
# ---------------------------------------------------------

CARPETA = Path(__file__).resolve().parents[2]

CARPETA_PROMPTS = (
    CARPETA / "prompts" / "02_rae_h_corregida"
)

CARPETA_RESPUESTAS = (
    CARPETA / "outputs" / "api" /
    "corrida_04_prompts_corregidos"
)

archivo_original = (
    CARPETA_RESPUESTAS /
    "corrida_api_20261207_181634_prompts.jsonl"
)

archivo_salida = (
    CARPETA_RESPUESTAS /
    "recuperacion_api_20261207_190004_prompts.jsonl"
)

if not archivo_original.exists():
    raise FileNotFoundError(
        f"No se encontró el archivo original: {archivo_original}"
    )

if not archivo_salida.exists():
    raise FileNotFoundError(
        f"No se encontró la recuperación existente: {archivo_salida}"
    )

if not CARPETA_PROMPTS.exists():
    raise FileNotFoundError(
        f"No se encontró la carpeta de prompts: {CARPETA_PROMPTS}"
    )

# ---------------------------------------------------------
# 3. IDENTIFICADOR DE LA RECUPERACIÓN
# ---------------------------------------------------------

# Se continúa la recuperación histórica existente.
# No se crea un archivo nuevo.

run_id = "20261207_190004"

# ---------------------------------------------------------
# 4. LEER LA CORRIDA ORIGINAL
# ---------------------------------------------------------

registros_originales = []

with open(archivo_original, "r", encoding="utf-8") as f:

    for numero_linea, linea in enumerate(f, start=1):

        if not linea.strip():
            continue

        try:
            registros_originales.append(json.loads(linea))

        except json.JSONDecodeError as e:
            print(
                f"ADVERTENCIA: línea {numero_linea} ilegible: {e}"
            )

# ---------------------------------------------------------
# 4B. LEER LA RECUPERACIÓN EXISTENTE
# ---------------------------------------------------------

registros_recuperacion = []

with open(archivo_salida, "r", encoding="utf-8") as f:

    for numero_linea, linea in enumerate(f, start=1):

        if not linea.strip():
            continue

        try:
            registros_recuperacion.append(json.loads(linea))

        except json.JSONDecodeError as e:
            print(
                f"ADVERTENCIA: línea {numero_linea} "
                f"ilegible en la recuperación: {e}"
            )

# ---------------------------------------------------------
# 5. IDENTIFICAR CONSULTAS EXITOSAS
# ---------------------------------------------------------

exitosas_originales = set()

for r in registros_originales:

    if (
        r.get("estado") == "exito"
        and r.get("respuesta_raw") is not None
    ):

        clave = (
            r.get("nombre_modelo"),
            r.get("condicion"),
            r.get("lote"),
            r.get("repeticion")
        )

        exitosas_originales.add(clave)

# Incorporar también los éxitos ya guardados
# en el archivo de recuperación existente.

for r in registros_recuperacion:

    if (
        r.get("estado") == "exito"
        and r.get("respuesta_raw") is not None
    ):

        clave = (
            r.get("nombre_modelo"),
            r.get("condicion"),
            r.get("lote"),
            r.get("repeticion")
        )

        exitosas_originales.add(clave)

# ---------------------------------------------------------
# 6. CONSTRUIR LA LISTA DE CONSULTAS PENDIENTES
# ---------------------------------------------------------

pendientes = []

for nombre_modelo, identificador_modelo in MODELOS.items():

    for condicion in CONDICIONES:

        for lote in LOTES:

            for repeticion in REPETICIONES:

                clave = (
                    nombre_modelo,
                    condicion,
                    lote,
                    repeticion
                )

                # Si ya fue exitosa, no se vuelve a ejecutar.
                if clave in exitosas_originales:
                    continue

                # Cargar el prompt original desde la carpeta prompts.
                nombre_archivo = f"lote{lote}_{condicion}.txt"

                ruta_prompt = CARPETA_PROMPTS / nombre_archivo

                if not ruta_prompt.exists():
                    raise FileNotFoundError(
                        f"No se encontró el prompt: {ruta_prompt}"
                    )

                with open(ruta_prompt, "r", encoding="utf-8") as f:
                    prompt = f.read()

                semilla = SEMILLA_BASE + repeticion - 1

                pendientes.append({
                    "clave": clave,
                    "modelo": identificador_modelo,
                    "nombre_modelo": nombre_modelo,
                    "condicion": condicion,
                    "lote": lote,
                    "repeticion": repeticion,
                    "semilla": semilla,
                    "prompt": prompt
                })


# ---------------------------------------------------------
# 7. MOSTRAR EL PLAN DE RECUPERACIÓN
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN DE CONSULTAS")
print("=" * 65)

print("Archivo original:", archivo_original.name)

print("Archivo de recuperación:", archivo_salida.name)
print("Registros en recuperación existente:", len(registros_recuperacion))
print("Consultas exitosas acumuladas:", len(exitosas_originales))

print(
    "Registros leídos:",
    len(registros_originales)
)

print(
    "Consultas exitosas originales:",
    len(exitosas_originales)
)

print(
    "Consultas a recuperar:",
    len(pendientes)
)

print("\nConsultas pendientes:")

for p in pendientes:

    print(
        p["nombre_modelo"],
        "|",
        p["condicion"],
        "| lote",
        p["lote"],
        "| repetición",
        p["repeticion"]
    )

print("\nArchivo nuevo:")
print(archivo_salida)

confirmacion = input(
    "\n¿Querés iniciar la recuperación? Escribí SI: "
)

if confirmacion.strip().upper() != "SI":

    print("\nRecuperación cancelada.")

    raise SystemExit


# ---------------------------------------------------------
# 8. FUNCIÓN PARA GUARDAR CADA CONSULTA
# ---------------------------------------------------------

def registrar(datos):

    with open(
        archivo_salida,
        "a",
        encoding="utf-8"
    ) as f:

        f.write(
            json.dumps(
                datos,
                ensure_ascii=False
            ) + "\n"
        )

        f.flush()


# ---------------------------------------------------------
# 9. EJECUTAR LOS REINTENTOS
# ---------------------------------------------------------

recuperadas = 0
fallidas = 0

for indice, p in enumerate(pendientes, start=1):

    print("\n" + "-" * 65)

    print(
        f"Recuperación {indice}/{len(pendientes)}"
    )

    print("Modelo:", p["nombre_modelo"])
    print("Condición:", p["condicion"])
    print("Lote:", p["lote"])
    print("Repetición:", p["repeticion"])
    print("Semilla:", p["semilla"])

    resultado_final = None
    error_final = None

    for intento in range(1, MAX_INTENTOS + 1):

        print(
            f"\nIntento {intento}/{MAX_INTENTOS}"
        )

        try:

            respuesta = cliente.chat.completions.create(
                model=p["modelo"],
                messages=[
                    {
                        "role": "user",
                        "content": p["prompt"]
                    }
                ],
                temperature=TEMPERATURA,
                seed=p["semilla"],
                extra_body=EXTRA
            )

            contenido = respuesta.choices[0].message.content

            resultado_final = {
                "respuesta_raw": contenido,
                "finish_reason": respuesta.choices[0].finish_reason,
                "usage": (
                    respuesta.usage.model_dump()
                    if respuesta.usage is not None
                    else None
                )
            }

            error_final = None

            print("ESTADO: EXITOSA")

            print(
                "Caracteres recibidos:",
                len(contenido or "")
            )

            break

        except Exception as e:

            error_final = (
                type(e).__name__ + ": " + str(e)
            )

            print("ESTADO: ERROR")
            print("Tipo:", type(e).__name__)
            print("Mensaje:", repr(str(e)))

            if intento < MAX_INTENTOS:

                print(
                    f"Esperando {PAUSA_ENTRE_INTENTOS} segundos..."
                )

                time.sleep(PAUSA_ENTRE_INTENTOS)


    # Construir registro de recuperación.

    registro = {
        "run_id_original": "20261207_181634",
        "run_id_recuperacion": run_id,
        "tipo_registro": "reintento_tecnico",
        "modelo": p["modelo"],
        "nombre_modelo": p["nombre_modelo"],
        "condicion": p["condicion"],
        "lote": p["lote"],
        "repeticion": p["repeticion"],
        "temperatura": TEMPERATURA,
        "semilla": p["semilla"],
        "extra_body": EXTRA,
        "response_format": None,
        "carpeta_prompts": "02_rae_h_corregida",
        "prompt": p["prompt"],
        "respuesta_raw": None,
        "finish_reason": None,
        "usage": None,
        "estado": None,
        "error": error_final
    }

    if resultado_final is not None:

        registro.update(resultado_final)

        registro["estado"] = "exito"

        recuperadas += 1

    else:

        registro["estado"] = "error"

        fallidas += 1

    registrar(registro)

    print("Registro guardado.")

    if indice < len(pendientes):

        time.sleep(PAUSA_ENTRE_CONSULTAS)


# ---------------------------------------------------------
# 10. RESUMEN FINAL
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN FINALIZADA")
print("=" * 65)

print("Consultas recuperadas:", recuperadas)
print("Consultas que siguen fallando:", fallidas)

print("\nSe continuará utilizando la recuperación existente:")
print(archivo_salida)

print("\nRun ID:", run_id)
