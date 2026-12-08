
#!/usr/bin/env python3
"""
Recolección automática de respuestas de Gemma y Qwen mediante la API del CCAD.

Diseño:
- 2 modelos
- 2 condiciones: minima y reglas
- 4 lotes por condición
- 3 repeticiones por lote

Total: 48 consultas.

Las respuestas originales se guardan en formato JSONL.
Una línea por cada consulta.
"""

import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI


# ---------------------------------------------------------
# 1. CONFIGURACIÓN GENERAL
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

# Identificadores comprobados en el servidor.
MODELOS = {
    "gemma4-26b": "vllm/gemma4-26b",
    "qwen4-35b": "vllm/qwen4-35b"
}

CONDICIONES = ["minima", "reglas"]

LOTES = [1, 2, 3, 4]

REPETICIONES = [1, 2, 3]

TEMPERATURA = 0.0

SEMILLA_BASE = 1234

# Parámetro probado con ambos modelos.
EXTRA = {
    "chat_template_kwargs": {
        "enable_thinking": False
    }
}



# ---------------------------------------------------------
# 2. RUTAS
# ---------------------------------------------------------

# Raíz del proyecto: prueba_2/
CARPETA = Path(__file__).resolve().parents[2]

# Versiones de prompts permitidas
VERSIONES_PROMPTS = {
    "01_originales": "01_originales",
    "02_rae_h_corregida": "02_rae_h_corregida",
    "03_json_id": "03_json_id",
    "04_json_id_no_alterar": "04_json_id_no_alterar"
}

parser = argparse.ArgumentParser()

parser.add_argument(
    "--prompts",
    choices=VERSIONES_PROMPTS.keys(),
    default="02_rae_h_corregida",
    help="Versión de prompts que se utilizará"
)

args = parser.parse_args()

CARPETA_PROMPTS = (
    CARPETA
    / "prompts"
    / VERSIONES_PROMPTS[args.prompts]
)

CARPETA_RESPUESTAS = CARPETA / "outputs" / "api"

CARPETA_RESPUESTAS.mkdir(
    parents=True,
    exist_ok=True
)




# ---------------------------------------------------------
# 3. IDENTIFICADOR DE LA CORRIDA
# ---------------------------------------------------------

inicio = datetime.now()

run_id = inicio.strftime("%Y%m%d_%H%M%S")

# El nombre de la versión identifica la procedencia de los prompts.
archivo_salida = (
    CARPETA_RESPUESTAS
    / f"corrida_api_{run_id}_{args.prompts}.jsonl"
)

# Protección adicional: no sobrescribir una corrida anterior.
if archivo_salida.exists():
    raise FileExistsError(
        f"El archivo de salida ya existe: {archivo_salida}"
    )


# ---------------------------------------------------------
# 4. CARGAR Y VERIFICAR LOS PROMPTS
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
            prompts[(condicion, lote)] = f.read()

        if not prompts[(condicion, lote)].strip():
            raise ValueError(
                f"El prompt está vacío: {nombre}"
            )

print("Todos los prompts se cargaron correctamente.")
print(f"Cantidad de prompts: {len(prompts)}")


# ---------------------------------------------------------
# 5. FUNCIÓN PARA GUARDAR CADA CONSULTA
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

        # Guardar inmediatamente cada resultado.
        f.flush()


# ---------------------------------------------------------
# 6. FUNCIÓN PARA CONSULTAR UN MODELO
# ---------------------------------------------------------

def consultar(modelo, prompt, semilla):

    respuesta = cliente.chat.completions.create(
        model=modelo,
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

    contenido = respuesta.choices[0].message.content

    return {
        "respuesta_raw": contenido,
        "finish_reason": respuesta.choices[0].finish_reason,
        "usage": (
            respuesta.usage.model_dump()
            if respuesta.usage is not None
            else None
        )
    }


# ---------------------------------------------------------
# 7. MOSTRAR EL DISEÑO ANTES DE EMPEZAR
# ---------------------------------------------------------

total = (
    len(MODELOS)
    * len(CONDICIONES)
    * len(LOTES)
    * len(REPETICIONES)
)

print("\n" + "=" * 65)
print("RECOLECCIÓN DE DATOS MEDIANTE API")
print("=" * 65)

print("Modelos:", len(MODELOS))
print("Condiciones:", len(CONDICIONES))
print("Lotes por condición:", len(LOTES))
print("Repeticiones:", len(REPETICIONES))
print("Total de consultas:", total)

print("Carpeta de prompts:", args.prompts)

print("\nArchivo de salida:")
print(archivo_salida)

confirmacion = input(
    "\n¿Querés iniciar las 48 consultas? Escribí SI para continuar: "
)

if confirmacion.strip().upper() != "SI":
    print("\nRecolección cancelada. No se realizaron consultas.")
    raise SystemExit


# ---------------------------------------------------------
# 8. EJECUTAR LAS CONSULTAS
# ---------------------------------------------------------

contador = 0
exitosas = 0
errores = 0

for nombre_modelo, identificador_modelo in MODELOS.items():

    for condicion in CONDICIONES:

        for lote in LOTES:

            prompt = prompts[(condicion, lote)]

            for repeticion in REPETICIONES:

                contador += 1

                # Una semilla distinta para cada repetición.
                semilla = SEMILLA_BASE + repeticion - 1

                print("\n" + "-" * 65)

                print(
                    f"Consulta {contador}/{total}"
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
                    "hora": hora,
                    "modelo": identificador_modelo,
                    "nombre_modelo": nombre_modelo,
                    "condicion": condicion,
                    "lote": lote,
                    "repeticion": repeticion,
                    "temperatura": TEMPERATURA,
                    "semilla": semilla,
                    "extra_body": EXTRA,
                    "response_format": None,
                    "carpeta_prompts": args.prompts,
                    "prompt": prompt,
                    "respuesta_raw": None,
                    "finish_reason": None,
                    "usage": None,
                    "estado": None,
                    "error": None
                }

                try:

                    resultado = consultar(
                        modelo=identificador_modelo,
                        prompt=prompt,
                        semilla=semilla
                    )

                    registro.update(resultado)

                    registro["estado"] = "exito"

                    exitosas += 1

                    print("ESTADO: EXITOSA")

                    print(
                        "Caracteres recibidos:",
                        len(resultado["respuesta_raw"] or "")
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

                    # Información adicional devuelta por la API
                    if hasattr(e, "response") and e.response is not None:
                        print("Respuesta del servidor:")
                        print(e.response.text)

                    if hasattr(e, "body"):
                        print("Cuerpo del error:")
                        print(e.body)

                # Registrar tanto los éxitos como los errores.
                registrar(registro)

                # Pequeña pausa entre consultas.
                time.sleep(1)


# ---------------------------------------------------------
# 9. RESUMEN FINAL
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RECOLECCIÓN FINALIZADA")
print("=" * 65)

print("Total de consultas:", contador)
print("Exitosas:", exitosas)
print("Errores:", errores)

print("\nArchivo generado:")
print(archivo_salida)

print("\nRun ID:", run_id)
