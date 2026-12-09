#!/usr/bin/env python3
"""
Recolección de respuestas de Gemma y Qwen para las pseudopalabras (corrida 07).

Diseño (igual que enviar.py):
- 2 modelos, 2 condiciones (mínima y reglas), N lotes, 3 repeticiones.
- Temperatura 0, semilla 1234 + repetición - 1, thinking desactivado.

Diferencias con enviar.py:
- Usa los prompts de prompts/05_pseudopalabras/.
- Es retomable: si el JSONL ya existe, no repite las consultas exitosas.
  Si se corta o hay errores, alcanza con volver a ejecutarlo
  (no hace falta un script de recuperación aparte).
- Una respuesta cortada (finish_reason distinto de 'stop') se guarda como
  'truncada' y se vuelve a pedir en la próxima ejecución.
- --simulacro muestra el plan sin llamar a la API ni leer el .env.

Uso (desde la raíz del proyecto):
    python src/api/enviar_pseudo.py --simulacro
    python src/api/enviar_pseudo.py

Las respuestas se guardan en:
    outputs/api/corrida_07_pseudopalabras/corrida_api_pseudo.jsonl
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from proyecto.prueba_2.src.analysis.experimentos.experimento_pseudopalabras.pseudo_comun import (
    CARPETA_CORRIDA_PSEUDO,
    CONDICIONES,
    PROMPTS_PSEUDO,
)

# ---------------------------------------------------------
# CONFIGURACIÓN (igual que en enviar.py)
# ---------------------------------------------------------

MODELOS = {
    "gemma4-26b": "vllm/gemma4-26b",
    "qwen4-35b": "vllm/qwen4-35b",
}

REPETICIONES = [1, 2, 3]
TEMPERATURA = 0.0
SEMILLA_BASE = 1234

EXTRA = {
    "chat_template_kwargs": {
        "enable_thinking": False
    }
}

ARCHIVO_SALIDA = CARPETA_CORRIDA_PSEUDO / "corrida_api_pseudo.jsonl"
CARPETA_PROMPTS_NOMBRE = "05_pseudopalabras"


# ---------------------------------------------------------
# UTILIDADES
# ---------------------------------------------------------

def clave(registro):
    return (
        registro.get("nombre_modelo"),
        registro.get("condicion"),
        int(registro.get("lote")),
        int(registro.get("repeticion")),
    )


def cargar_exitosas():
    """Claves de las consultas ya exitosas en los JSONL de la corrida."""
    exitosas = set()

    if not CARPETA_CORRIDA_PSEUDO.exists():
        return exitosas

    for archivo in sorted(CARPETA_CORRIDA_PSEUDO.glob("*.jsonl")):
        with open(archivo, "r", encoding="utf-8-sig") as f:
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
                except (json.JSONDecodeError, TypeError, ValueError):
                    print(
                        f"Advertencia: registro ilegible en "
                        f"{archivo.name}, línea {numero}."
                    )

    return exitosas


def cargar_prompts():
    """Lee los prompts de cada condición y lote; controla que existan."""
    prompts = {}

    for condicion in CONDICIONES:
        archivos = sorted(PROMPTS_PSEUDO.glob(f"lote*_{condicion}.txt"))

        if not archivos:
            sys.exit(
                f"No hay prompts de la condición {condicion!r} en "
                f"{PROMPTS_PSEUDO}. Corré primero generar_prompts_pseudo.py."
            )

        for archivo in archivos:
            lote = int(archivo.stem.split("_")[0].replace("lote", ""))
            texto = archivo.read_text(encoding="utf-8-sig")

            if not texto.strip():
                sys.exit(f"El prompt está vacío: {archivo}")

            prompts[(condicion, lote)] = texto

    lotes_por_condicion = {
        condicion: sorted(l for c, l in prompts if c == condicion)
        for condicion in CONDICIONES
    }

    if len({tuple(v) for v in lotes_por_condicion.values()}) != 1:
        sys.exit(
            "Las condiciones no tienen los mismos lotes: "
            f"{lotes_por_condicion}"
        )

    return prompts


def crear_cliente():
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv(dotenv_path=RAIZ / ".env")

    base_url = os.getenv("CCAD_BASE_URL")
    api_key = os.getenv("CCAD_API_KEY")

    if not base_url or not api_key:
        sys.exit("Falta CCAD_BASE_URL o CCAD_API_KEY en el archivo .env")

    return OpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=300.0,
        max_retries=0,
    )


def registrar(datos):
    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)

    with open(ARCHIVO_SALIDA, "a", encoding="utf-8") as f:
        f.write(json.dumps(datos, ensure_ascii=False) + "\n")
        f.flush()


# ---------------------------------------------------------
# PRINCIPAL
# ---------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Consulta a los modelos con las pseudopalabras."
    )
    parser.add_argument("--simulacro", action="store_true",
                        help="Muestra el plan sin llamar a la API.")
    parser.add_argument("--max-intentos", type=int, default=3)
    parser.add_argument("--pausa-intentos", type=int, default=15)
    parser.add_argument("--pausa-consultas", type=int, default=3)
    args = parser.parse_args()

    prompts = cargar_prompts()
    lotes = sorted({lote for _, lote in prompts})
    exitosas = cargar_exitosas()

    pendientes = []

    for nombre_modelo, identificador in MODELOS.items():
        for condicion in CONDICIONES:
            for lote in lotes:
                for repeticion in REPETICIONES:
                    k = (nombre_modelo, condicion, lote, repeticion)

                    if k in exitosas:
                        continue

                    pendientes.append({
                        "nombre_modelo": nombre_modelo,
                        "modelo": identificador,
                        "condicion": condicion,
                        "lote": lote,
                        "repeticion": repeticion,
                        "semilla": SEMILLA_BASE + repeticion - 1,
                        "prompt": prompts[(condicion, lote)],
                    })

    total = (
        len(MODELOS) * len(CONDICIONES) * len(lotes) * len(REPETICIONES)
    )

    print("\n" + "=" * 65)
    print("CORRIDA 07: PSEUDOPALABRAS (API)")
    print("=" * 65)
    print("Modelos:", ", ".join(MODELOS))
    print("Condiciones:", ", ".join(CONDICIONES))
    print("Lotes:", lotes)
    print("Repeticiones:", REPETICIONES)
    print("Consultas del diseño:", total)
    print("Ya exitosas:", len(exitosas))
    print("Pendientes:", len(pendientes))
    print("Archivo de salida:", ARCHIVO_SALIDA)

    if not pendientes:
        print("\nNo hay consultas pendientes. La corrida está completa.")
        return

    if args.simulacro:
        primero = pendientes[0]
        print("\nSIMULACRO: no se envía nada a la API.")
        print(
            f"Primera consulta pendiente: {primero['nombre_modelo']} | "
            f"{primero['condicion']} | lote {primero['lote']} | "
            f"rep {primero['repeticion']} | semilla {primero['semilla']}"
        )
        print("\nFinal del primer prompt (para revisar la lista):")
        print("-" * 65)
        print(primero["prompt"][-600:])
        print("-" * 65)
        return

    confirmacion = input(
        f"\n¿Querés enviar {len(pendientes)} consultas? Escribí SI para continuar: "
    )

    if confirmacion.strip().upper() != "SI":
        print("\nCancelado. No se realizaron consultas.")
        return

    cliente = crear_cliente()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    exitosas_nuevas = truncadas = errores = 0

    for indice, p in enumerate(pendientes, start=1):
        print("\n" + "-" * 65)
        print(f"Consulta {indice}/{len(pendientes)}")
        print("Modelo:", p["nombre_modelo"])
        print("Condición:", p["condicion"])
        print("Lote:", p["lote"])
        print("Repetición:", p["repeticion"])
        print("Semilla:", p["semilla"])

        registro = {
            "run_id": run_id,
            "hora": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tipo_registro": "pseudopalabras",
            "modelo": p["modelo"],
            "nombre_modelo": p["nombre_modelo"],
            "condicion": p["condicion"],
            "lote": p["lote"],
            "repeticion": p["repeticion"],
            "temperatura": TEMPERATURA,
            "semilla": p["semilla"],
            "extra_body": EXTRA,
            "response_format": None,
            "carpeta_prompts": CARPETA_PROMPTS_NOMBRE,
            "prompt": p["prompt"],
            "respuesta_raw": None,
            "finish_reason": None,
            "usage": None,
            "estado": None,
            "error": None,
        }

        for intento in range(1, args.max_intentos + 1):
            print(f"Intento {intento}/{args.max_intentos}")

            try:
                respuesta = cliente.chat.completions.create(
                    model=p["modelo"],
                    messages=[{"role": "user", "content": p["prompt"]}],
                    temperature=TEMPERATURA,
                    seed=p["semilla"],
                    extra_body=EXTRA,
                )

                contenido = respuesta.choices[0].message.content

                if contenido is None:
                    raise ValueError("La API devolvió una respuesta sin contenido.")

                registro["respuesta_raw"] = contenido
                registro["finish_reason"] = respuesta.choices[0].finish_reason
                registro["usage"] = (
                    respuesta.usage.model_dump()
                    if respuesta.usage is not None
                    else None
                )
                registro["error"] = None

                if registro["finish_reason"] == "stop":
                    registro["estado"] = "exito"
                    exitosas_nuevas += 1
                    print("ESTADO: EXITOSA | caracteres:", len(contenido))
                else:
                    registro["estado"] = "truncada"
                    truncadas += 1
                    print(
                        "ESTADO: TRUNCADA | finish_reason:",
                        registro["finish_reason"],
                    )

                break

            except Exception as e:
                registro["estado"] = "error"
                registro["error"] = type(e).__name__ + ": " + str(e)
                print("ESTADO: ERROR |", type(e).__name__, "|", repr(str(e)))

                if intento < args.max_intentos:
                    print(f"Esperando {args.pausa_intentos} segundos...")
                    time.sleep(args.pausa_intentos)

        if registro["estado"] == "error":
            errores += 1

        registrar(registro)

        if indice < len(pendientes):
            time.sleep(args.pausa_consultas)

    print("\n" + "=" * 65)
    print("FIN DE LA EJECUCIÓN")
    print("=" * 65)
    print("Exitosas:", exitosas_nuevas)
    print("Truncadas:", truncadas)
    print("Con error:", errores)
    print("Run ID:", run_id)

    if truncadas or errores:
        print(
            "\nQuedaron consultas pendientes. Volvé a ejecutar este script: "
            "solo repetirá las que faltan."
        )


if __name__ == "__main__":
    main()
