#!/usr/bin/env python3
"""
Compara la exactitud en palabras reales y en pseudopalabras, por modelo,
condición y categoría de contacto vocálico.

Entradas (no se modifican):
- CSV de comparar.py para las palabras reales (por defecto, corrida 06).
- CSV de comparar_pseudo.py (corrida 07).
- corpus_tres_referencias.xlsx y corpus_pseudopalabras.xlsx
  (categoría de cada palabra y palabra real base de cada pseudopalabra).

Medida por palabra: promedio de las respuestas disponibles (como significancia.py).

Salidas en reports/tables/:
- real_vs_pseudo_<metrica>_<fecha>.csv  (tabla por modelo, condición y categoría)
- real_vs_pseudo_<metrica>_<fecha>.txt  (informe completo)

Cómo leerlo:
- Delta = exactitud en pseudopalabras - exactitud en palabras reales (en pp).
  Negativo: el modelo rinde peor sin haber visto la palabra.
- Delta emparejado: cada pseudopalabra contra su propia palabra real base.
  Es la comparación más limpia: controla qué palabras se eligieron.
- La fila silabeador-reglas/base es el control: un sistema basado solo en reglas
  no puede haber memorizado nada. Si también cae, las pseudopalabras son
  intrínsecamente más difíciles y la caída de los modelos no prueba memorización.

Uso (desde la raíz del proyecto):
    python src/analysis/real_vs_pseudo.py
    python src/analysis/real_vs_pseudo.py --metrica estricta --corrida-real 06
    python src/analysis/real_vs_pseudo.py --sin-conflictivas
"""

import argparse
import random
import sys
from collections import defaultdict
from datetime import datetime
from math import comb
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RAIZ))

from src.analysis.experimentos.experimento_pseudopalabras.pseudo_comun import (
    BASE,
    CARPETA_COMPARACIONES,
    CARPETA_TABLAS,
    leer_pseudo,
    leer_real,
    limpiar_categoria,
    normalizar,
)

# "silabeo": el silabeo coincide con el oro (definición de la hoja Comparación).
# "estricta": silabeo, tónica y pretónica correctos a la vez.
METRICAS = {
    "silabeo": "silabeo_ok",
    "tonica_pos": "tonica_pos_ok",
    "pretonica": "pretonica_ok",
    "pretonica_condicionada": "pretonica_condicionada_ok",
    "estricta": "estricta_ok",
}


# ============================================================
# LECTURA
# ============================================================

def buscar_detalle(corrida):
    patron = f"comparacion_detalle_corrida_{corrida}_*.csv"

    if str(corrida) == "07":
        carpeta = RAIZ / "data" / "processed" / "pseudopalabras"
    else:
        carpeta = RAIZ / "data" / "processed" / "comparaciones_corregidas"

    archivos = sorted(carpeta.glob(patron))

    if not archivos:
        raise SystemExit(
            f"No se encontró ningún archivo {patron} en {carpeta}"
        )

    return archivos[-1]


def leer_detalle(ruta, columna_metrica):
    df = pd.read_csv(ruta, encoding="utf-8-sig", dtype={"id": str})

    requeridas = ["sistema", "condicion", "palabra", "respondida", columna_metrica]
    faltantes = [c for c in requeridas if c not in df.columns]

    if faltantes:
        raise SystemExit(f"{ruta.name} no tiene las columnas {faltantes}")

    for columna in ("respondida", columna_metrica, "conflictiva"):
        if columna in df.columns:
            df[columna] = pd.to_numeric(df[columna], errors="coerce")

    df["palabra"] = df["palabra"].map(normalizar)
    return df


def medias_por_palabra(df, columna):
    """{(sistema, condicion): {palabra: promedio de las respuestas disponibles}}"""
    datos = df[df["respondida"] == 1].dropna(subset=[columna])
    promedios = datos.groupby(["sistema", "condicion", "palabra"])[columna].mean()

    resultado = defaultdict(dict)
    for (sistema, condicion, palabra), valor in promedios.items():
        resultado[(sistema, condicion)][palabra] = float(valor)

    return resultado


# ============================================================
# ESTADÍSTICA
# ============================================================

def mcnemar_exacto(b, c):
    """p-valor bilateral exacto de McNemar."""
    n = b + c

    if n == 0:
        return 1.0

    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / (2 ** n))


def ic_bootstrap_por_base(grupos, n_boot, rng):
    """
    IC percentil del 95 % de la diferencia media emparejada.
    Se remuestrean las palabras reales base (no las pseudopalabras sueltas),
    porque las pseudopalabras de una misma base no son independientes.
    """
    n = len(grupos)

    if n == 0:
        return float("nan"), float("nan")

    medias = []

    for _ in range(n_boot):
        total, cantidad = 0.0, 0

        for _ in range(n):
            grupo = grupos[rng.randrange(n)]
            total += sum(grupo)
            cantidad += len(grupo)

        medias.append(total / cantidad)

    medias.sort()

    return (
        medias[int(0.025 * n_boot)],
        medias[min(int(0.975 * n_boot), n_boot - 1)],
    )


def promedio(valores):
    valores = list(valores)
    return sum(valores) / len(valores) if valores else float("nan")


# ============================================================
# ANÁLISIS DE UN SISTEMA
# ============================================================

def analizar_sistema(reales, pseudos, cat_real, cat_pseudo, base_de,
                     n_boot, rng):
    """Devuelve (filas por categoría, resumen general)."""
    categorias = sorted(
        {cat_real[p] for p in reales} | {cat_pseudo[p] for p in pseudos}
    )

    filas = []

    for categoria in categorias + [None]:
        r = [v for p, v in reales.items()
             if categoria is None or cat_real[p] == categoria]

        s = [v for p, v in pseudos.items()
             if categoria is None or cat_pseudo[p] == categoria]

        pares = [
            (pseudos[p], reales[base_de[p]])
            for p in pseudos
            if base_de[p] in reales
            and (categoria is None or cat_pseudo[p] == categoria)
        ]

        exacta_real = 100 * promedio(r)
        exacta_pseudo = 100 * promedio(s)
        exacta_base = 100 * promedio(real for _, real in pares)

        filas.append({
            "categoria": categoria or "TODAS",
            "n_real": len(r),
            "exacta_real": exacta_real,
            "n_pseudo": len(s),
            "exacta_pseudo": exacta_pseudo,
            "delta_pp": exacta_pseudo - exacta_real,
            "n_pares": len(pares),
            "exacta_real_base": exacta_base,
            "delta_emparejado_pp": exacta_pseudo - exacta_base
            if pares else float("nan"),
        })

    # ---- resumen general: IC bootstrap por base y McNemar ----
    diferencias_por_base = defaultdict(list)
    b = c = 0

    for p in pseudos:
        base = base_de[p]

        if base not in reales:
            continue

        diferencias_por_base[base].append(pseudos[p] - reales[base])

        voto_real = int(reales[base] > 0.5)
        voto_pseudo = int(pseudos[p] > 0.5)

        if voto_real and not voto_pseudo:
            b += 1
        elif voto_pseudo and not voto_real:
            c += 1

    grupos = list(diferencias_por_base.values())
    inferior, superior = ic_bootstrap_por_base(grupos, n_boot, rng)

    resumen = {
        "ic_inferior_pp": 100 * inferior,
        "ic_superior_pp": 100 * superior,
        "solo_real": b,
        "solo_pseudo": c,
        "p_mcnemar": mcnemar_exacto(b, c),
        "n_pares": sum(len(g) for g in grupos),
        "n_bases": len(grupos),
    }

    return filas, resumen


# ============================================================
# PRINCIPAL
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Exactitud en palabras reales vs pseudopalabras."
    )
    parser.add_argument("--corrida-real", default="06",
                        help="Corrida de palabras reales (por defecto 06).")
    parser.add_argument("--detalle-real", default=None,
                        help="CSV de comparar.py (en vez de buscar el último).")
    parser.add_argument("--detalle-pseudo", default=None,
                        help="CSV de comparar_pseudo.py (en vez de buscar el último).")
    parser.add_argument("--metrica", choices=METRICAS.keys(), default="silabeo")
    parser.add_argument("--boot", type=int, default=2000)
    parser.add_argument("--semilla", type=int, default=1)
    parser.add_argument("--sin-conflictivas", action="store_true",
                        help="Excluye las palabras reales conflictivas "
                             "(y las pseudopalabras que derivan de ellas).")
    parser.add_argument("--categoria-exacta", action="store_true",
                        help="No quita lo que está entre paréntesis en las categorías.")
    args = parser.parse_args()

    columna = METRICAS[args.metrica]

    ruta_real = Path(args.detalle_real) if args.detalle_real \
        else buscar_detalle(args.corrida_real)
    ruta_pseudo = Path(args.detalle_pseudo) if args.detalle_pseudo \
        else buscar_detalle("07")

    if not ruta_real.is_absolute():
        ruta_real = RAIZ / ruta_real
    if not ruta_pseudo.is_absolute():
        ruta_pseudo = RAIZ / ruta_pseudo

    for ruta in (ruta_real, ruta_pseudo):
        if not ruta.exists():
            raise SystemExit(f"No se encuentra el archivo: {ruta}")

    salida = []

    def emitir(texto=""):
        print(texto)
        salida.append(texto)

    # ---------------- datos ----------------
    df_real = leer_detalle(ruta_real, columna)
    df_pseudo = leer_detalle(ruta_pseudo, columna)

    corpus_real = leer_real()
    pseudo = leer_pseudo()

    cat_real = {
        p: limpiar_categoria(d["categoria_cruda"], args.categoria_exacta)
        for p, d in corpus_real.items()
    }
    cat_pseudo = {
        x["palabra"]: limpiar_categoria(x["categoria_cruda"], args.categoria_exacta)
        for x in pseudo
    }
    base_de = {x["palabra"]: x["base"] for x in pseudo}

    sin_categoria = sorted(set(df_real["palabra"]) - set(cat_real))
    if sin_categoria:
        raise SystemExit(
            "Hay palabras del CSV real que no están en corpus_tres_referencias.xlsx: "
            f"{sin_categoria[:10]}"
        )

    sin_base = sorted(b for b in base_de.values() if b not in cat_real)
    if sin_base:
        raise SystemExit(f"Palabras reales base que no están en el corpus: {sin_base}")

    distintas = [
        (p, cat_pseudo[p], cat_real[b]) for p, b in base_de.items()
        if cat_pseudo[p] != cat_real[b]
    ]

    conflictivas = set()
    if "conflictiva" in df_real.columns:
        conflictivas = set(df_real.loc[df_real["conflictiva"] == 1, "palabra"])

    medias_real = medias_por_palabra(df_real, columna)
    medias_pseudo = medias_por_palabra(df_pseudo, columna)

    if args.sin_conflictivas:
        # Excluir palabras reales conflictivas.
        for clave_sistema in medias_real:
            for palabra in list(medias_real[clave_sistema]):
                if palabra in conflictivas:
                    del medias_real[clave_sistema][palabra]

        # Excluir pseudopalabras cuya base sea conflictiva.
        pseudo_excluidas = {
            palabra
            for palabra, base in base_de.items()
            if base in conflictivas
        }

        for clave_sistema in medias_pseudo:
            for palabra in list(medias_pseudo[clave_sistema]):
                if palabra in pseudo_excluidas:
                    del medias_pseudo[clave_sistema][palabra]

        # Mantener coherentes las categorías y las bases.
        cat_pseudo = {
            palabra: categoria
            for palabra, categoria in cat_pseudo.items()
            if palabra not in pseudo_excluidas
        }

        base_de = {
            palabra: base
            for palabra, base in base_de.items()
            if palabra not in pseudo_excluidas
        }

    sistemas = sorted(set(medias_real) & set(medias_pseudo))
    solo_real = sorted(set(medias_real) - set(medias_pseudo))
    solo_pseudo = sorted(set(medias_pseudo) - set(medias_real))

    # ---------------- encabezado ----------------
    emitir("EXACTITUD EN PALABRAS REALES VS PSEUDOPALABRAS")
    emitir(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    emitir(f"Palabras reales: {ruta_real.name}")
    emitir(f"Pseudopalabras:  {ruta_pseudo.name}")
    emitir(
        f"Métrica: {args.metrica} ({columna})"
        + (" | sin palabras reales conflictivas" if args.sin_conflictivas else "")
    )
    emitir(f"Remuestreos bootstrap: {args.boot} | semilla: {args.semilla}")
    emitir(
        f"Palabras reales únicas: {len(cat_real)} | "
        f"pseudopalabras: {len(base_de)} | "
        f"bases distintas: {len(set(base_de.values()))}"
    )

    if solo_real:
        emitir(f"Sin pseudopalabras (se omiten): {solo_real}")
    if solo_pseudo:
        emitir(f"Sin palabras reales (se omiten): {solo_pseudo}")
    if distintas:
        emitir(
            f"AVISO: {len(distintas)} pseudopalabras tienen otra categoría que su "
            f"base (ej.: {distintas[:3]})."
        )

    emitir("\nCategorías (palabras reales / pseudopalabras):")
    cuenta_real = pd.Series(list(cat_real.values())).value_counts()
    cuenta_pseudo = pd.Series(list(cat_pseudo.values())).value_counts()
    for categoria in sorted(set(cuenta_real.index) | set(cuenta_pseudo.index)):
        emitir(
            f"  {categoria:<40}"
            f"{int(cuenta_real.get(categoria, 0)):>5}"
            f"{int(cuenta_pseudo.get(categoria, 0)):>5}"
        )

    # ---------------- análisis ----------------
    rng = random.Random(args.semilla)
    tabla, resumenes = [], []

    for sistema, condicion in sistemas:
        filas, resumen = analizar_sistema(
            medias_real[(sistema, condicion)],
            medias_pseudo[(sistema, condicion)],
            cat_real, cat_pseudo, base_de, args.boot, rng,
        )

        for fila in filas:
            tabla.append({"sistema": sistema, "condicion": condicion, **fila})

        general = next(f for f in filas if f["categoria"] == "TODAS")
        resumenes.append((sistema, condicion, general, resumen))

    # ---------------- resumen por sistema ----------------
    emitir("\n" + "=" * 110)
    emitir("RESUMEN POR SISTEMA (exactitud en %, Delta en puntos porcentuales)")
    emitir("=" * 110)
    emitir(
        f"{'Sistema':<20}{'Cond.':<8}{'Reales':>8}{'Pseudo':>8}{'Delta':>8}"
        f"{'Real base':>11}{'Delta emp.':>12}{'IC 95 %':>20}"
        f"{'Solo real':>11}{'Solo pseudo':>13}{'p McNemar':>11}"
    )

    for sistema, condicion, g, r in resumenes:
        emitir(
            f"{sistema:<20}{condicion:<8}"
            f"{g['exacta_real']:>8.1f}{g['exacta_pseudo']:>8.1f}{g['delta_pp']:>8.1f}"
            f"{g['exacta_real_base']:>11.1f}{g['delta_emparejado_pp']:>12.1f}"
            f"{'[' + format(r['ic_inferior_pp'], '.1f') + ', ' + format(r['ic_superior_pp'], '.1f') + ']':>20}"
            f"{r['solo_real']:>11}{r['solo_pseudo']:>13}{r['p_mcnemar']:>11.4f}"
        )

    # ---------------- detalle por categoría ----------------
    df_tabla = pd.DataFrame(tabla)

    renombres = {
        "sistema": "Sistema",
        "condicion": "Cond.",
        "categoria": "Categoría",
        "n_real": "n reales",
        "exacta_real": "Exactitud real",
        "n_pseudo": "n pseudo",
        "exacta_pseudo": "Exactitud pseudo",
        "delta_pp": "Δ pseudo − real (pp)",
        "n_pares": "n pares",
        "exacta_real_base": "Exactitud real (bases)",
        "delta_emparejado_pp": "Δ emparejado (pp)",
    }

    emitir("\n" + "=" * 110)
    emitir("DETALLE POR CATEGORÍA")
    emitir("=" * 110)

    for (sistema, condicion), grupo in df_tabla.groupby(
        ["sistema", "condicion"], sort=False
    ):
        emitir(f"\n{sistema} | {condicion}")
        emitir(
            grupo.drop(columns=["sistema", "condicion"])
            .rename(columns=renombres)
            .round(1)
            .to_string(index=False)
        )

    # ---------------- notas ----------------
    emitir("\n" + "=" * 110)
    emitir("NOTAS")
    emitir("=" * 110)
    emitir(
        "- Delta = pseudopalabras − palabras reales. Si el Delta de los modelos es "
        "claramente más negativo que el de la fila silabeador-reglas/base "
        "(que no memoriza), una parte del rendimiento en palabras reales viene "
        "de silabeos vistos en el entrenamiento."
    )
    emitir(
        "- Delta emparejado: cada pseudopalabra contra su palabra real base. "
        "El IC es un bootstrap que remuestrea las palabras base, porque las "
        "pseudopalabras de una misma base no son independientes."
    )
    emitir(
        "- McNemar exacto sobre el voto mayoritario de las repeticiones "
        "(empate = incorrecto). 'Solo real': acierta la base y falla su "
        "pseudopalabra; 'Solo pseudo': al revés. Como las pseudopalabras de una "
        "misma base se cuentan por separado, el p es orientativo."
    )
    emitir(
        "- Las categorías con pocas palabras (1 a 3) son solo descriptivas. "
        "No se aplica corrección por comparaciones múltiples."
    )
    emitir(
        "- Una caída en pseudopalabras también puede venir de que el texto "
        "inventado se tokeniza peor, no solo de la falta de memorización."
    )

    # ---------------- archivos ----------------
    CARPETA_TABLAS.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")

    ruta_csv = CARPETA_TABLAS / f"real_vs_pseudo_{args.metrica}_{marca}.csv"
    ruta_txt = CARPETA_TABLAS / f"real_vs_pseudo_{args.metrica}_{marca}.txt"

    df_tabla.round(2).to_csv(ruta_csv, index=False, encoding="utf-8-sig")
    ruta_txt.write_text("\n".join(salida) + "\n", encoding="utf-8")

    print(f"\nTabla guardada en: {ruta_csv}")
    print(f"Informe guardado en: {ruta_txt}")


if __name__ == "__main__":
    main()
