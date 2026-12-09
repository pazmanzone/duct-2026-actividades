#!/usr/bin/env python3
"""
Genera los prompts de pseudopalabras (prompts/05_pseudopalabras/).

- Usa como plantilla los prompts de 04_json_id_no_alterar (mínima y reglas),
  de modo que la única diferencia con la corrida 06 sea la lista de palabras.
- Mezcla las pseudopalabras con una semilla fija, para que cada lote tenga
  categorías variadas (como en los lotes de palabras reales).
- Antes de generar, controla el corpus: frecuencia cero en wordfreq,
  que ninguna coincida con una palabra real del corpus, que el oro tenga
  las mismas letras que la pseudopalabra, y avisa si el oro difiere de pylabeador.
- Guarda lotes_pseudo.csv con el contenido de cada lote.
- No modifica el Excel ni los prompts de la plantilla.

Uso (desde la raíz del proyecto):
    python src/analysis/generar_prompts_pseudo.py
    python src/analysis/generar_prompts_pseudo.py --tamano-lote 50 --semilla 2026
"""

import argparse
import json
import random
import sys
from collections import Counter

import pandas as pd

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from proyecto.prueba_2.src.analysis.experimentos.experimento_pseudopalabras.pseudo_comun import (
    CONDICIONES,
    PROMPTS_PLANTILLA,
    PROMPTS_PSEUDO,
    leer_pseudo,
    leer_real,
    limpiar_categoria,
)


def verificar(pseudo, real):
    """Devuelve (problemas, avisos). Los problemas impiden generar."""
    problemas, avisos = [], []

    vistas = Counter(x["palabra"] for x in pseudo)
    for palabra, veces in vistas.items():
        if veces > 1:
            problemas.append(f"Pseudopalabra repetida: {palabra} ({veces} veces).")

    for x in pseudo:
        p = x["palabra"]

        if x["zipf"] is None:
            avisos.append(
                f"{p}: sin frecuencia wordfreq (corré verificar_pseudopalabras.py)."
            )
        elif x["zipf"] > 0:
            problemas.append(
                f"{p}: frecuencia wordfreq = {x['zipf']} (> 0). Descartala o revisala en el DLE."
            )

        if p in real:
            problemas.append(f"{p}: coincide con una palabra real del corpus.")

        if x["base"] not in real:
            problemas.append(
                f"{p}: la palabra real base {x['base']!r} no está en el corpus real."
            )

        if not x["silabeo"]:
            problemas.append(f"{p}: no tiene silabeo oro.")
        elif x["silabeo"].replace("-", "") != p:
            problemas.append(
                f"{p}: el oro {x['silabeo']!r} no tiene las mismas letras que la pseudopalabra."
            )

        if x["pylabeador"] and x["pylabeador"] != x["silabeo"]:
            avisos.append(
                f"{p}: oro={x['silabeo']} / pylabeador={x['pylabeador']} "
                "(debería estar dentro de las convenciones declaradas)."
            )

        if not x["pylabeador"]:
            avisos.append(f"{p}: sin referencia de pylabeador.")

    return problemas, avisos


def construir_prompt(plantilla, elementos):
    """Reemplaza la lista de entrada de la plantilla por la de los lotes."""
    marcador = plantilla.rfind("Entrada:")

    if marcador == -1:
        raise ValueError("La plantilla no contiene la marca 'Entrada:'.")

    encabezado = plantilla[: marcador + len("Entrada:")]

    cantidad = len(elementos)
    if cantidad != 50:
        encabezado = encabezado.replace(
            "las 50 palabras", f"las {cantidad} palabras"
        )

    lineas = [
        "  " + json.dumps(
            {"id": e["id"], "palabra": e["palabra"]}, ensure_ascii=False
        )
        for e in elementos
    ]

    return encabezado + "\n[\n" + ",\n".join(lineas) + "\n]"


def main():
    parser = argparse.ArgumentParser(
        description="Genera los prompts de pseudopalabras."
    )
    parser.add_argument("--tamano-lote", type=int, default=50)
    parser.add_argument("--semilla", type=int, default=2026,
                        help="Semilla de la mezcla de pseudopalabras.")
    parser.add_argument("--sobrescribir", action="store_true",
                        help="Permite reemplazar prompts ya generados.")
    parser.add_argument("--forzar", action="store_true",
                        help="Genera aunque haya problemas en el control.")
    parser.add_argument("--categoria-exacta", action="store_true",
                        help="No quita lo que está entre paréntesis en las categorías.")
    args = parser.parse_args()

    pseudo = leer_pseudo()
    real = leer_real()

    print(f"Pseudopalabras leídas: {len(pseudo)}")
    print(f"Palabras reales únicas en el corpus: {len(real)}")

    # ---------------- control del corpus ----------------
    problemas, avisos = verificar(pseudo, real)

    cuenta_dle = Counter(x["dle"] or "(vacío)" for x in pseudo)
    print("\nColumna 'Revisar en DLE (manual)':", dict(cuenta_dle))

    categorias = Counter(
        limpiar_categoria(x["categoria_cruda"], args.categoria_exacta)
        for x in pseudo
    )
    print("\nPseudopalabras por categoría:")
    for categoria, n in sorted(categorias.items()):
        print(f"  {categoria:<40}{n:>4}")

    if avisos:
        print(f"\nAVISOS ({len(avisos)}):")
        for aviso in avisos:
            print(" -", aviso)

    if problemas:
        print(f"\nPROBLEMAS ({len(problemas)}):")
        for problema in problemas:
            print(" -", problema)

        if not args.forzar:
            sys.exit(
                "\nNo se generaron prompts. Corregí el corpus "
                "(o usá --forzar si entendés el riesgo)."
            )

    # ---------------- destino ----------------
    if PROMPTS_PSEUDO.exists() and any(PROMPTS_PSEUDO.glob("lote*.txt")):
        if not args.sobrescribir:
            sys.exit(
                f"\nYa existen prompts en {PROMPTS_PSEUDO}. "
                "Usá --sobrescribir para reemplazarlos."
            )

    # ---------------- lotes ----------------
    orden = list(range(len(pseudo)))
    random.Random(args.semilla).shuffle(orden)

    lotes = [
        orden[i:i + args.tamano_lote]
        for i in range(0, len(orden), args.tamano_lote)
    ]

    PROMPTS_PSEUDO.mkdir(parents=True, exist_ok=True)

    for condicion in CONDICIONES:
        ruta_plantilla = PROMPTS_PLANTILLA / f"lote1_{condicion}.txt"

        if not ruta_plantilla.exists():
            sys.exit(f"No se encontró la plantilla: {ruta_plantilla}")

        plantilla = ruta_plantilla.read_text(encoding="utf-8-sig")

        for numero, indices in enumerate(lotes, start=1):
            elementos = [pseudo[i] for i in indices]
            texto = construir_prompt(plantilla, elementos)

            destino = PROMPTS_PSEUDO / f"lote{numero}_{condicion}.txt"
            destino.write_text(texto, encoding="utf-8")

    # ---------------- mapa de lotes ----------------
    filas = []

    for numero, indices in enumerate(lotes, start=1):
        for posicion, i in enumerate(indices, start=1):
            x = pseudo[i]
            filas.append({
                "lote": numero,
                "posicion": posicion,
                "id": x["id"],
                "pseudopalabra": x["palabra"],
                "categoria": limpiar_categoria(
                    x["categoria_cruda"], args.categoria_exacta
                ),
                "palabra_real_base": x["base"],
            })

    pd.DataFrame(filas).to_csv(
        PROMPTS_PSEUDO / "lotes_pseudo.csv",
        index=False,
        encoding="utf-8-sig",
    )

    print(f"\nLotes generados: {len(lotes)} "
          f"(tamaños: {[len(l) for l in lotes]})")
    print(f"Condiciones: {', '.join(CONDICIONES)}")
    print(f"Semilla de la mezcla: {args.semilla}")
    print(f"Carpeta: {PROMPTS_PSEUDO}")
    print("Mapa de lotes: lotes_pseudo.csv")


if __name__ == "__main__":
    main()
