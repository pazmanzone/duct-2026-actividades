
#!/usr/bin/env python3
"""
Experimento few-shot para prueba_2.

V0  = sin ejemplos
V1  = un ejemplo rotativo
V5  = cinco ejemplos en orden aleatorio
V5R = cinco ejemplos + reglas declarativas

Guarda cada respuesta inmediatamente en JSONL.
Permite reanudar una corrida sin repetir consultas exitosas.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook


# ---------------------------------------------------------
# RUTAS Y CONFIGURACIÓN
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[4]
EXAMPLES_PATH = Path(__file__).resolve().parent / "ejemplos_fewshot.json"

# Permite importar el cliente API del proyecto.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MODELOS = {
    "gemma4-26b": "vllm/gemma4-26b",
    "qwen4-35b": "vllm/qwen4-35b",
}

CONDICIONES = ("V0", "V1", "V5", "V5R")
TEMPERATURA = 0.0
SEMILLA_BASE = 7319

EXTRA = {
    "chat_template_kwargs": {
        "enable_thinking": False
    }
}


REGLAS = """REGLAS DE SILABEO
1. Vocales abiertas: a, e, o. Vocales cerradas átonas: i, u, ü. Vocales cerradas tónicas (con tilde): í, ú.
2. Diptongo (una sola sílaba): vocal abierta + cerrada átona, o dos cerradas distintas.
3. Triptongo (una sola sílaba): cerrada átona + abierta + cerrada átona. La "y" al final de palabra cuenta como cerrada átona.
4. Hiato (dos sílabas): dos vocales abiertas, dos vocales iguales y cualquier combinación con cerrada tónica con tilde.
5. La h intercalada no influye en la formación de diptongos ni hiatos. Se conserva en la representación escrita.
6. Una consonante entre vocales va con la vocal siguiente.
7. Dos consonantes se separan, salvo los grupos pr, pl, br, bl, fr, fl, gr, gl, cr, cl, tr, dr, que van juntos con la vocal siguiente. Los dígrafos ch, ll y rr no se separan. "qu" y "gu" antes de e/i son dígrafos.
8. Con tres o cuatro consonantes, se agrupan las dos últimas con la vocal siguiente si forman un grupo inseparable; el resto va con la vocal anterior.

REGLAS DE ACENTUACIÓN
9. Si la palabra tiene tilde, la sílaba con tilde es la tónica.
10. Si no tiene tilde: las palabras terminadas en vocal, n o s son graves; el resto son agudas. Las terminadas en "y" son agudas.
11. Los monosílabos tienen una sola sílaba, que es la tónica.
12. La sílaba pretónica es la inmediatamente anterior a la tónica. Si la tónica es la primera sílaba, no hay pretónica: escribí "—".
"""


# ---------------------------------------------------------
# CORPUS Y EJEMPLOS
# ---------------------------------------------------------

def localizar_corpus(ruta_indicada: str | None) -> Path:
    if ruta_indicada:
        p = Path(ruta_indicada).expanduser()
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            raise FileNotFoundError(f"No se encontró el corpus: {p}")
        return p

    candidatos = [
        ROOT / "data" / "processed" / "corpus_tres_referencias.xlsx",
        ROOT / "data" / "raw" / "prueba_2" / "corpus_tres_referencias.xlsx",
        ROOT / "corpus_tres_referencias.xlsx",
        ROOT / "data" / "raw" / "prueba_2" / "corpus_silabeo_204_prueba2_rae_h.xlsx",
    ]

    for p in candidatos:
        if p.exists():
            return p

    raise FileNotFoundError(
        "No encontré el corpus. Usá --corpus con la ruta al Excel."
    )


def cargar_muestra(ruta: Path) -> list[dict]:
    wb = load_workbook(ruta, read_only=True, data_only=True)
    ws = wb["Corpus"] if "Corpus" in wb.sheetnames else wb.active

    filas = ws.iter_rows(values_only=True)
    encabezados = [
        str(x).strip() if x is not None else ""
        for x in next(filas)
    ]

    idx = {nombre: i for i, nombre in enumerate(encabezados)}

    if "Palabra" not in idx:
        raise ValueError("El corpus no contiene una columna 'Palabra'.")

    salida = []
    vistos = set()

    for fila in filas:
        palabra = fila[idx["Palabra"]] if idx["Palabra"] < len(fila) else None

        if not palabra:
            continue

        palabra = str(palabra).strip()
        clave = palabra.casefold()

        if clave in vistos:
            continue

        vistos.add(clave)
        salida.append({
            "id": f"{len(salida) + 1:03d}",
            "palabra": palabra,
        })

    wb.close()

    if len(salida) != 200:
        print(
            f"ADVERTENCIA: se encontraron {len(salida)} palabras únicas; "
            "se esperaban 200."
        )

    return salida


def cargar_ejemplos() -> list[dict]:
    datos = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
    return datos["ejemplos"]


def validar_ejemplos(muestra: list[dict], ejemplos: list[dict]) -> None:
    palabras_prueba = {x["palabra"].casefold() for x in muestra}
    ids = [x["id"] for x in ejemplos]

    if len(ids) != len(set(ids)):
        raise ValueError("Hay identificadores repetidos en los ejemplos.")

    for e in ejemplos:
        if e["palabra"].casefold() in palabras_prueba:
            raise ValueError(
                f"El ejemplo {e['palabra']!r} aparece en la muestra."
            )


def salida_ejemplo(e: dict) -> dict:
    return {
        "id": e["id"],
        "palabra": e["palabra"],
        "silabeo": e["silabeo"],
        "tonica": e["tonica"],
        "pretonica": e["pretonica"],
    }


# ---------------------------------------------------------
# PROMPTS
# ---------------------------------------------------------

def construir_prompt(
    muestra: list[dict],
    condicion: str,
    ejemplos: list[dict],
) -> str:

    lineas = [
        "Separá en sílabas cada una de las palabras de la lista e indicá su sílaba tónica y su sílaba pretónica.",
        "Seguí la convención ortográfica de la RAE para separar sílabas.",
        'Separá las sílabas con guiones. Si no hay sílaba pretónica, escribí "—".',
    ]

    if condicion == "V5R":
        lineas.extend(["", REGLAS])

    if ejemplos:
        lineas.extend(["", "EJEMPLOS RESUELTOS"])
        lineas.append(
            "Los siguientes ejemplos muestran el formato y la aplicación "
            "del criterio. Usalos como demostraciones; resolvé cada palabra "
            "de evaluación según sus propias características."
        )

        for e in ejemplos:
            entrada = {
                "id": e["id"],
                "palabra": e["palabra"],
            }
            lineas.append(
                "Entrada: " + json.dumps(entrada, ensure_ascii=False)
            )
            lineas.append(
                "Salida: " + json.dumps(
                    salida_ejemplo(e),
                    ensure_ascii=False
                )
            )

    entrada = {"palabras": muestra}

    lineas.extend([
        "",
        "Entrada (JSON):",
        json.dumps(entrada, ensure_ascii=False, indent=2),
        "",
        "Respondé únicamente con una línea JSON por palabra, "
        "sin texto adicional ni explicaciones.",
        'Cada línea debe tener exactamente los campos "id", "palabra", '
        '"silabeo", "tonica" y "pretonica".',
        'Copiá el "id" y la "palabra" exactamente como aparecen en la entrada, '
        "sin modificar letras ni tildes.",
        'Si no hay sílaba pretónica, escribí "—".',
    ])

    return "\n".join(lineas)


# ---------------------------------------------------------
# JSONL Y REANUDACIÓN
# ---------------------------------------------------------

def guardar_jsonl(ruta: Path, registro: dict) -> None:
    with ruta.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def cargar_exitos(ruta: Path) -> tuple[set, str | None]:
    exitos = set()
    run_id = None

    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe el archivo para reanudar: {ruta}"
        )

    with ruta.open("r", encoding="utf-8") as f:
        for linea in f:
            try:
                registro = json.loads(linea)
            except json.JSONDecodeError:
                print("ADVERTENCIA: se ignoró una línea JSONL dañada.")
                continue

            if run_id is None:
                run_id = registro.get("run_id")

            if registro.get("estado") == "exito":
                clave = (
                    registro.get("modelo"),
                    registro.get("condicion"),
                    registro.get("repeticion"),
                )
                exitos.add(clave)

    return exitos, run_id


# ---------------------------------------------------------
# EXPERIMENTO
# ---------------------------------------------------------

def main() -> None:

    ap = argparse.ArgumentParser(
        description="Experimento few-shot de prueba_2."
    )

    ap.add_argument("--corpus", help="Ruta al corpus xlsx.")
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument(
        "--modelos",
        nargs="+",
        choices=MODELOS.keys(),
        default=list(MODELOS),
    )
    ap.add_argument(
        "--condiciones",
        nargs="+",
        choices=CONDICIONES,
        default=list(CONDICIONES),
    )
    ap.add_argument("--semilla-base", type=int, default=SEMILLA_BASE)
    ap.add_argument("--pausa", type=float, default=2.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--si", action="store_true")
    ap.add_argument(
        "--reanudar",
        help="Ruta de un JSONL anterior para continuar la corrida.",
    )

    args = ap.parse_args()

    if args.repeticiones < 1:
        ap.error("--repeticiones debe ser al menos 1.")

    corpus = localizar_corpus(args.corpus)
    muestra = cargar_muestra(corpus)
    ejemplos = cargar_ejemplos()
    validar_ejemplos(muestra, ejemplos)

    out_prompts = ROOT / "data" / "processed" / "fewshot" / "prompts"
    out_prompts.mkdir(parents=True, exist_ok=True)

    out_api = ROOT / "respuestas" / "api"
    out_api.mkdir(parents=True, exist_ok=True)

    # Preparar el archivo de resultados.
    if args.reanudar:
        archivo_salida = Path(args.reanudar).expanduser()

        if not archivo_salida.is_absolute():
            archivo_salida = ROOT / archivo_salida

        exitos_guardados, run_id = cargar_exitos(archivo_salida)

        if not run_id:
            run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        print(f"REANUDANDO: {archivo_salida}")
        print(f"Consultas exitosas ya guardadas: {len(exitos_guardados)}")

    else:
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        archivo_salida = out_api / f"fewshot_{run_id}.jsonl"
        exitos_guardados = set()

    # V1: distribuir los cinco ejemplos entre las repeticiones.
    orden_v1 = list(ejemplos)
    random.Random(args.semilla_base).shuffle(orden_v1)

    plan = []

    for nombre_modelo in args.modelos:
        for condicion in args.condiciones:
            for rep in range(1, args.repeticiones + 1):

                rng = random.Random(args.semilla_base + rep)

                if condicion == "V0":
                    seleccion = []

                elif condicion == "V1":
                    seleccion = [
                        orden_v1[(rep - 1) % len(orden_v1)]
                    ]

                else:
                    seleccion = list(ejemplos)
                    rng.shuffle(seleccion)

                prompt = construir_prompt(
                    muestra,
                    condicion,
                    seleccion,
                )

                semilla = args.semilla_base + rep - 1

                nombre_prompt = (
                    f"{nombre_modelo}_{condicion}_rep{rep:02d}.txt"
                )

                ruta_prompt = out_prompts / nombre_prompt
                ruta_prompt.write_text(prompt, encoding="utf-8")

                plan.append({
                    "nombre_modelo": nombre_modelo,
                    "modelo": MODELOS[nombre_modelo],
                    "condicion": condicion,
                    "repeticion": rep,
                    "semilla": semilla,
                    "ejemplos": seleccion,
                    "prompt": prompt,
                    "ruta_prompt": ruta_prompt,
                })

    pendientes = [
        p for p in plan
        if (
            p["modelo"],
            p["condicion"],
            p["repeticion"],
        ) not in exitos_guardados
    ]

    print(f"Corpus: {corpus}")
    print(f"Palabras únicas de evaluación: {len(muestra)}")
    print("Ejemplos:", ", ".join(e["palabra"] for e in ejemplos))
    print(f"Consultas planificadas: {len(plan)}")
    print(f"Consultas pendientes: {len(pendientes)}")
    print(f"Prompts guardados en: {out_prompts}")
    print(f"Archivo de resultados: {archivo_salida}")

    if args.dry_run:
        print("DRY RUN: no se llamó a la API.")
        return

    if not pendientes:
        print("No quedan consultas pendientes.")
        return

    if not args.si:
        confirmacion = input(
            f"\nSe enviarán {len(pendientes)} consultas a la API. "
            "Escribí SI para continuar: "
        )

        if confirmacion.strip().upper() != "SI":
            print("Experimento cancelado. Los prompts quedaron guardados.")
            return

    # Se reutiliza el cliente API del proyecto.
    from src.api.cliente_api import consultar

    max_intentos = 3

    for n, p in enumerate(pendientes, start=1):

        print(
            f"\n[{n}/{len(pendientes)}] "
            f"{p['nombre_modelo']} | {p['condicion']} "
            f"| rep {p['repeticion']} | semilla {p['semilla']}",
            flush=True,
        )

        respuesta_raw = None
        error = None
        finish_reason = None
        usage = None

        for intento in range(1, max_intentos + 1):

            try:
                r = consultar(
                    modelo=p["modelo"],
                    prompt=p["prompt"],
                    temperatura=TEMPERATURA,
                    semilla=p["semilla"],
                    extra=EXTRA,
                )

                respuesta_raw = r.choices[0].message.content

                if respuesta_raw is None:
                    raise ValueError("La API devolvió contenido vacío.")

                finish_reason = r.choices[0].finish_reason
                usage = (
                    r.usage.model_dump()
                    if r.usage is not None
                    else None
                )

                error = None
                break

            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"

                print(
                    f"  Intento {intento}/{max_intentos}: {error}",
                    flush=True,
                )

                if intento < max_intentos:
                    time.sleep(10 * intento)

        registro = {
            "experimento": "fewshot",
            "run_id": run_id,
            "hora": datetime.now().astimezone().isoformat(),
            "modelo": p["modelo"],
            "nombre_modelo": p["nombre_modelo"],
            "condicion": p["condicion"],
            "repeticion": p["repeticion"],
            "temperatura": TEMPERATURA,
            "semilla": p["semilla"],
            "extra_body": EXTRA,
            "orden_ejemplos": [
                e["id"] for e in p["ejemplos"]
            ],
            "palabras_ejemplo": [
                e["palabra"] for e in p["ejemplos"]
            ],
            "prompt_file": str(p["ruta_prompt"].relative_to(ROOT)),
            "prompt": p["prompt"],
            "respuesta_raw": respuesta_raw,
            "finish_reason": finish_reason,
            "usage": usage,
            "estado": "exito" if respuesta_raw is not None else "error",
            "error": error,
        }

        # Guardado inmediato, incluso si la consulta terminó en error.
        guardar_jsonl(archivo_salida, registro)

        print(f"  Guardado: {registro['estado']}", flush=True)

        if n < len(pendientes):
            time.sleep(args.pausa)

    print("\nExperimento finalizado.")
    print("Resultados:", archivo_salida)


if __name__ == "__main__":
    main()
