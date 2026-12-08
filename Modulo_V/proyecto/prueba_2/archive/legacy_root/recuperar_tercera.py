#!/usr/bin/env python3
"""
Recupera las consultas faltantes de la corrida 3:
- Modelos: Gemma 4 y Qwen 4
- Prompts originales: prompts_v1
- Condiciones: minima y reglas
- 4 lotes x 3 repeticiones

El script:
1. Lee la corrida original.
2. Detecta las consultas que ya tienen una respuesta exitosa.
3. También revisa recuperaciones anteriores y evita repetir éxitos.
4. Ejecuta solamente las consultas pendientes.
5. Guarda cada resultado inmediatamente en JSONL.
6. Si se interrumpe, al volver a ejecutarlo retoma las consultas pendientes.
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

load_dotenv()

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

CARPETA = Path(__file__).resolve().parent
CARPETA_PROMPTS = CARPETA / "prompts_v1"
CARPETA_RESPUESTAS = CARPETA / "respuestas" / "api"

archivo_original = (
    CARPETA_RESPUESTAS /
    "corrida_api_20261207_175047_prompts_v1.jsonl"
)

if not archivo_original.exists():
    raise FileNotFoundError(
        f"No se encontró el archivo original: {archivo_original}"
    )

if not CARPETA_PROMPTS.exists():
    raise FileNotFoundError(
        f"No se encontró la carpeta de prompts: {CARPETA_PROMPTS}"
    )

CARPETA_RESPUESTAS.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------
# 3. LEER LA CORRIDA ORIGINAL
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
# 4. IDENTIFICAR CONSULTAS EXITOSAS ORIGINALES
# ---------------------------------------------------------

def obtener_clave(registro):
    return (
        registro.get("nombre_modelo"),
        registro.get("condicion"),
        registro.get("lote"),
        registro.get("repeticion")
    )


exitosas = set()

for r in registros_originales:
    if (
        r.get("estado") == "exito"
        and r.get("respuesta_raw") is not None
    ):
        exitosas.add(obtener_clave(r))


# ---------------------------------------------------------
# 5. ENCONTRAR O CREAR EL ARCHIVO DE RECUPERACIÓN
# ---------------------------------------------------------

recuperaciones_anteriores = sorted(
    CARPETA_RESPUESTAS.glob(
        "recuperacion_api_*_prompts_v1.jsonl"
    )
)

if recuperaciones_anteriores:
    archivo_salida = recuperaciones_anteriores[-1]
    print(
        "\nSe encontró una recuperación anterior. "
        "Se continuará en ese archivo:"
    )
    print(archivo_salida.name)
else:
    run_id_nuevo = datetime.now().strftime("%Y%m%d_%H%M%S")
    archivo_salida = (
        CARPETA_RESPUESTAS /
        f"recuperacion_api_{run_id_nuevo}_prompts_v1.jsonl"
    )


# ---------------------------------------------------------
# 6. INCORPORAR ÉXITOS DE RECUPERACIONES ANTERIORES
# ---------------------------------------------------------

if archivo_salida.exists():
    with open(archivo_salida, "r", encoding="utf-8") as f:
        for numero_linea, linea in enumerate(f, start=1):
            if not linea.strip():
                continue

            try:
                r = json.loads(linea)
            except json.JSONDecodeError as e:
                print(
                    f"ADVERTENCIA: línea {numero_linea} "
                    f"ilegible en recuperación: {e}"
                )
                continue

            if (
                r.get("estado") == "exito"
                and r.get("respuesta_raw") is not None
            ):
                exitosas.add(obtener_clave(r))


# ---------------------------------------------------------
# 7. CONSTRUIR LA LISTA DE CONSULTAS PENDIENTES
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

                if clave in exitosas:
                    continue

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
# 8. MOSTRAR Y CONFIRMAR EL PLAN
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN DE LA CORRIDA 3")
print("=" * 65)

print("Archivo original:", archivo_original.name)
print("Carpeta de prompts:", CARPETA_PROMPTS.name)
print("Registros originales:", len(registros_originales))
print("Consultas exitosas identificadas:", len(exitosas))
print("Consultas pendientes:", len(pendientes))

if len(registros_originales) != 33:
    print(
        "\nADVERTENCIA: se esperaban 33 registros originales. "
        "Revisá el archivo antes de continuar."
    )

if len(pendientes) != 15:
    print(
        "\nADVERTENCIA: se esperaban 15 consultas pendientes. "
        "Revisá el listado antes de continuar."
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

print("\nArchivo de salida:")
print(archivo_salida)

if not pendientes:
    print("\nNo hay consultas pendientes. No se enviará nada a la API.")
    raise SystemExit

confirmacion = input(
    "\nSi el listado es correcto, escribí SI para iniciar: "
)

if confirmacion.strip().upper() != "SI":
    print("\nRecuperación cancelada.")
    raise SystemExit


# ---------------------------------------------------------
# 9. FUNCIÓN PARA GUARDAR CADA CONSULTA
# ---------------------------------------------------------

def registrar(datos):
    with open(archivo_salida, "a", encoding="utf-8") as f:
        f.write(
            json.dumps(datos, ensure_ascii=False) + "\n"
        )
        f.flush()


# ---------------------------------------------------------
# 10. EJECUTAR LAS CONSULTAS PENDIENTES
# ---------------------------------------------------------

recuperadas = 0
fallidas = 0

for indice, p in enumerate(pendientes, start=1):

    print("\n" + "-" * 65)
    print(f"Recuperación {indice}/{len(pendientes)}")
    print("Modelo:", p["nombre_modelo"])
    print("Condición:", p["condicion"])
    print("Lote:", p["lote"])
    print("Repetición:", p["repeticion"])
    print("Semilla:", p["semilla"])

    resultado_final = None
    error_final = None

    for intento in range(1, MAX_INTENTOS + 1):

        print(f"\nIntento {intento}/{MAX_INTENTOS}")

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

            if contenido is None:
                raise ValueError(
                    "La API devolvió una respuesta sin contenido."
                )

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
            print("Caracteres recibidos:", len(contenido))
            break

        except Exception as e:
            error_final = type(e).__name__ + ": " + str(e)

            print("ESTADO: ERROR")
            print("Tipo:", type(e).__name__)
            print("Mensaje:", repr(str(e)))

            if intento < MAX_INTENTOS:
                print(
                    f"Esperando {PAUSA_ENTRE_INTENTOS} segundos..."
                )
                time.sleep(PAUSA_ENTRE_INTENTOS)

    registro = {
        "run_id_original": "20261207_175047",
        "run_id_recuperacion": archivo_salida.stem,
        "tipo_registro": "consulta_pendiente",
        "hora": datetime.now().astimezone().isoformat(),
        "modelo": p["modelo"],
        "nombre_modelo": p["nombre_modelo"],
        "condicion": p["condicion"],
        "lote": p["lote"],
        "repeticion": p["repeticion"],
        "temperatura": TEMPERATURA,
        "semilla": p["semilla"],
        "extra_body": EXTRA,
        "response_format": None,
        "carpeta_prompts": "prompts_v1",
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
# 11. RESUMEN FINAL
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECUPERACIÓN FINALIZADA")
print("=" * 65)

print("Consultas recuperadas en esta ejecución:", recuperadas)
print("Consultas que siguen fallando:", fallidas)
print("Archivo generado/actualizado:", archivo_salida)
print("\nSi quedaron errores, podés volver a ejecutar este mismo script:")
print("detectará los éxitos guardados y reintentará solo lo pendiente.")
