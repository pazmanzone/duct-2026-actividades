
#!/usr/bin/env python3
"""
Clasifica los tipos de error de los modelos y de la línea base.

Lee el CSV generado por src/analysis/comparar.py.
No modifica los datos originales.
Genera un CSV de detalle en data/processed/.
"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import sys

import pandas as pd

# Raíz del proyecto
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from src.analysis import comparar as C

CARPETA_PROCESADOS = RAIZ / "data" / "processed" / "comparaciones"
BASE = "silabeador-reglas"

VOC = set("aeiouáéíóúü")

EXTRA = {
    "vv": "separó un diptongo o triptongo (hiato falso)",
    "h": "frontera de más junto a h",
    "cc": "frontera consonántica de más",
}

FALTA = {
    "vv": "fusionó un hiato en diptongo",
    "h": "frontera junto a h omitida",
    "cc": "frontera consonántica omitida",
}


# ============================================================
# UTILIDADES
# ============================================================

def sils(texto):
    texto = C.normalizar(texto)
    return [x for x in texto.split("-") if x]


def fronteras(silabas):
    posiciones = set()
    acumulado = 0

    for silaba in silabas[:-1]:
        acumulado += len(silaba)
        posiciones.add(acumulado)

    return posiciones


def tipo_frontera(texto, posicion):
    izq, der = texto[posicion - 1], texto[posicion]

    if "h" in (izq, der):
        return "h"

    if izq in VOC and der in VOC:
        return "vv"

    return "cc"


def idx_ton(silabas, tonica):
    tonica = C.normalizar(tonica)

    for i, silaba in enumerate(silabas):
        if silaba == tonica:
            return i

    return None


def tipo_acento(silabas, indice):
    if len(silabas) == 1:
        return "monosílaba"

    return {
        0: "aguda",
        1: "grave",
        2: "esdrújula",
    }.get(len(silabas) - 1 - indice, "sobresdrújula")


# ============================================================
# CLASIFICACIÓN DE ERRORES
# ============================================================

def errores_silabeo(gold_ss, llm_ss):
    if gold_ss == llm_ss:
        return []

    gold = "".join(gold_ss)
    llm = "".join(llm_ss)

    if gold != llm:
        return ["alteró las letras o tildes de la palabra"]

    extra = sorted(fronteras(llm_ss) - fronteras(gold_ss))
    falta = sorted(fronteras(gold_ss) - fronteras(llm_ss))

    etiquetas = []

    for e in list(extra):
        for m in list(falta):
            te = tipo_frontera(gold, e)
            tm = tipo_frontera(gold, m)

            if abs(e - m) == 1 and te != "vv" and tm != "vv":
                if "h" in (te, tm):
                    etiquetas.append("frontera junto a h desplazada")
                else:
                    etiquetas.append("frontera consonántica desplazada")

                extra.remove(e)
                falta.remove(m)
                break

    etiquetas += [EXTRA[tipo_frontera(gold, e)] for e in extra]
    etiquetas += [FALTA[tipo_frontera(gold, m)] for m in falta]

    return sorted(set(etiquetas))


def errores_tonica(gold_ss, gold_t, llm_ss, llm_t):
    if C.normalizar_campo(gold_t) == C.normalizar_campo(llm_t):
        return []

    li = idx_ton(llm_ss, llm_t)

    if li is None:
        return ["la tónica no es una sílaba de su propio silabeo"]

    if llm_ss != gold_ss:
        return ["tónica errada y silabeo distinto al oro (doble error)"]

    gi = idx_ton(gold_ss, gold_t)

    if gi is None:
        return ["tónica errada (silabeo correcto)"]

    return [
        f"palabra {tipo_acento(gold_ss, gi)} marcada como "
        f"{tipo_acento(llm_ss, li)}"
    ]


def errores_pretonica(gold_ss, gold_t, gold_p, llm_ss, llm_t, llm_p):
    gp = C.normalizar_campo(gold_p)
    lp = C.normalizar_campo(llm_p)

    if gp == lp:
        return []

    sil_ok = gold_ss == llm_ss
    ton_ok = (
        C.normalizar_campo(gold_t)
        == C.normalizar_campo(llm_t)
    )

    if sil_ok and ton_ok:
        if gp == "—":
            return ["inventó una pretónica (la tónica es la primera sílaba)"]

        if lp == "—":
            return ["omitió la pretónica (dijo que no había)"]

        return [
            "eligió otra sílaba como pretónica "
            "(silabeo y tónica correctos)"
        ]

    li = idx_ton(llm_ss, llm_t)

    if li is not None:
        esperada = llm_ss[li - 1] if li > 0 else "—"

        if lp != esperada:
            return [
                "pretónica incoherente con la tónica "
                "que marcó el propio modelo"
            ]

    return [
        "pretónica errada por arrastre de un error previo "
        "(silabeo o tónica)"
    ]


# ============================================================
# LECTURA DEL CSV
# ============================================================

def buscar_detalle(corrida):
    patron = f"comparacion_detalle_corrida_{corrida}_*.csv"
    archivos = sorted(CARPETA_PROCESADOS.glob(patron))

    if not archivos:
        raise SystemExit(
            f"No se encontró ningún CSV para la corrida {corrida} "
            f"en {CARPETA_PROCESADOS}"
        )

    return archivos[-1]


def leer_detalle(ruta):
    df = pd.read_csv(ruta, encoding="utf-8-sig")

    requeridas = [
        "corrida", "sistema", "condicion", "repeticion",
        "palabra", "categoria",
        "silabeo_oro", "tonica_oro", "pretonica_oro",
        "silabeo_llm", "tonica_llm", "pretonica_llm",
        "respondida",
    ]

    faltantes = [c for c in requeridas if c not in df.columns]

    if faltantes:
        raise SystemExit(
            f"El CSV no contiene las columnas necesarias: {faltantes}"
        )

    return df


# ============================================================
# ANÁLISIS PRINCIPAL
# ============================================================

def analizar(df):
    cuentas = defaultdict(Counter)
    respondidas = Counter()
    por_palabra = defaultdict(
        lambda: {"n": 0, "err": 0, "malas": Counter()}
    )

    detalle = []
    base_dif = []

    faltantes = 0

    for _, fila in df.iterrows():
        r = fila.to_dict()

        if int(r["respondida"]) != 1:
            faltantes += 1
            continue

        palabra = C.normalizar(r["palabra"])

        gs = sils(r["silabeo_oro"])
        ls = sils(r["silabeo_llm"])

        e_s = errores_silabeo(gs, ls)

        e_t = errores_tonica(
            gs, r["tonica_oro"],
            ls, r["tonica_llm"]
        )

        e_p = errores_pretonica(
            gs, r["tonica_oro"], r["pretonica_oro"],
            ls, r["tonica_llm"], r["pretonica_llm"]
        )

        sistema = r["sistema"]

        # Línea base
        if sistema == BASE:
            if e_s or e_t or e_p:
                base_dif.append((palabra, r, e_s, e_t, e_p))
            continue

        clave = (sistema, r["condicion"])
        respondidas[clave] += 1

        for campo, etiquetas in (
            ("silabeo", e_s),
            ("tonica", e_t),
            ("pretonica", e_p),
        ):
            for etiqueta in etiquetas:
                cuentas[clave][(campo, etiqueta)] += 1

        pp = por_palabra[palabra]
        pp["n"] += 1

        if e_s or e_t or e_p:
            pp["err"] += 1

            detalle.append({
                "corrida": r["corrida"],
                "carpeta_prompts": r.get("carpeta_prompts"),
                "sistema": sistema,
                "modelo": r.get("modelo"),
                "condicion": r["condicion"],
                "lote": r.get("lote"),
                "repeticion": r["repeticion"],
                "id": r.get("id"),
                "palabra": palabra,
                "palabra_devuelta": r.get("palabra_devuelta"),
                "palabra_coincide": r.get("palabra_coincide"),
                "categoria": r["categoria"],
                "oro_silabeo": r["silabeo_oro"],
                "llm_silabeo": r["silabeo_llm"],
                "oro_tonica": r["tonica_oro"],
                "llm_tonica": r["tonica_llm"],
                "oro_pretonica": r["pretonica_oro"],
                "llm_pretonica": r["pretonica_llm"],
                "errores_silabeo": " | ".join(e_s),
                "errores_tonica": " | ".join(e_t),
                "errores_pretonica": " | ".join(e_p),
            })

        if e_s:
            pp["malas"][C.normalizar(r["silabeo_llm"])] += 1

    return cuentas, respondidas, por_palabra, detalle, base_dif, faltantes


# ============================================================
# INFORMES
# ============================================================

def mostrar_informe(cuentas, respondidas, por_palabra, base_dif, faltantes):

    print("\n=== CONTROL GENERAL ===")
    print("Respuestas faltantes:", faltantes)

    print("\n=== DISCREPANCIAS DE LA LÍNEA BASE ===")

    if not base_dif:
        print("  Ninguna")
    else:
        for palabra, r, e_s, e_t, e_p in base_dif:
            print(
                f"  {palabra}: "
                f"silabeo={r['silabeo_oro']} / {r['silabeo_llm']}; "
                f"tónica={r['tonica_oro']} / {r['tonica_llm']}; "
                f"pretónica={r['pretonica_oro']} / {r['pretonica_llm']}"
            )
            print("   Errores:", e_s + e_t + e_p)

    modelos = sorted({s for s, _ in respondidas})

    nombres = {
        "silabeo": "ERRORES DE SILABEO",
        "tonica": "ERRORES DE TÓNICA",
        "pretonica": "ERRORES DE PRETÓNICA",
    }

    for modelo in modelos:
        condiciones = [
            c for c in ("minima", "reglas")
            if (modelo, c) in respondidas
        ]

        print("\n" + "=" * 100)
        print(f"Modelo: {modelo}")
        print(
            "Respuestas analizadas: "
            + ", ".join(
                f"{c}: {respondidas[(modelo, c)]}"
                for c in condiciones
            )
        )
        print("=" * 100)

        for campo, titulo in nombres.items():
            etiquetas = sorted(
                {
                    e
                    for c in condiciones
                    for cp, e in cuentas[(modelo, c)]
                    if cp == campo
                },
                key=lambda e: -sum(
                    cuentas[(modelo, c)][(campo, e)]
                    for c in condiciones
                ),
            )

            print(f"\n{titulo}")

            if not etiquetas:
                print("  Sin errores")
                continue

            print(
                f"  {'Categoría de error':<68}"
                + "".join(f"{c:>16}" for c in condiciones)
            )

            for etiqueta in etiquetas:
                celdas = []

                for condicion in condiciones:
                    n = cuentas[(modelo, condicion)][(campo, etiqueta)]
                    total = respondidas[(modelo, condicion)]
                    porcentaje = 100 * n / total if total else 0

                    celdas.append(f"{n} ({porcentaje:.1f}%)")

                print(
                    f"  {etiqueta:<68}"
                    + "".join(f"{x:>16}" for x in celdas)
                )

    print("\n" + "=" * 100)
    print("PALABRAS CON MAYOR PROPORCIÓN DE ERRORES")
    print("=" * 100)

    ranking = sorted(
        por_palabra.items(),
        key=lambda kv: -kv[1]["err"] / max(kv[1]["n"], 1)
    )[:15]

    print(
        f"  {'Palabra':<16}{'Con error':>12}   "
        "Silabeo incorrecto más frecuente"
    )

    for palabra, datos in ranking:
        mala = datos["malas"].most_common(1)

        frecuente = (
            f"{mala[0][0]} (x{mala[0][1]})"
            if mala
            else "(solo tónica/pretónica)"
        )

        print(
            f"  {palabra:<16}"
            f"{datos['err']:>4}/{datos['n']:<7}   "
            f"{frecuente}"
        )


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Análisis de tipos de error por corrida."
    )

    parser.add_argument(
        "--corrida",
        required=True,
        choices=["03", "04", "05", "06"],
        help="Número de corrida que se analizará."
    )

    parser.add_argument(
        "--detalle",
        default=None,
        help="Ruta de un CSV específico de comparación."
    )

    args = parser.parse_args()

    ruta = (
        Path(args.detalle)
        if args.detalle
        else buscar_detalle(args.corrida)
    )

    if not ruta.is_absolute():
        ruta = RAIZ / ruta

    if not ruta.exists():
        raise SystemExit(f"No se encuentra el archivo: {ruta}")

    print("Corrida:", args.corrida)
    print("Archivo de comparación:", ruta)

    df = leer_detalle(ruta)

    cuentas, respondidas, por_palabra, detalle, base_dif, faltantes = (
        analizar(df)
    )

    mostrar_informe(
        cuentas, respondidas, por_palabra, base_dif, faltantes
    )

    CARPETA_PROCESADOS.mkdir(parents=True, exist_ok=True)

    marca = datetime.now().strftime("%Y%m%d_%H%M%S")

    salida = (
        CARPETA_PROCESADOS
        / f"errores_detalle_corrida_{args.corrida}_{marca}.csv"
    )

    columnas = [
        "corrida", "carpeta_prompts", "sistema", "modelo",
        "condicion", "lote", "repeticion", "id",
        "palabra", "palabra_devuelta", "palabra_coincide",
        "categoria",
        "oro_silabeo", "llm_silabeo",
        "oro_tonica", "llm_tonica",
        "oro_pretonica", "llm_pretonica",
        "errores_silabeo", "errores_tonica",
        "errores_pretonica",
    ]

    pd.DataFrame(detalle, columns=columnas).to_csv(
        salida,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nDetalle de respuestas con errores:", salida)
    print("Respuestas con algún error:", len(detalle))


if __name__ == "__main__":
    main()
