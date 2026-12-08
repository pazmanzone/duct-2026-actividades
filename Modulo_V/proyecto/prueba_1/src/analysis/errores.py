#!/usr/bin/env python3
"""
Análisis de TIPOS de error de los modelos (y de la línea base).

Requisitos: haber corrido antes `python comparar.py` (genera comparacion_detalle.csv)
y tener comparar.py y silabeador_compacto.py en la misma carpeta.

Uso:  python errores.py
Salida: tablas en pantalla + errores_detalle.csv (una fila por respuesta con algún error).
"""
import argparse
import csv
import glob
import os
from collections import Counter, defaultdict

import comparar as C

VOC = set("aeiouáéíóúü")
EXTRA = {"vv": "separó un diptongo o triptongo (hiato falso)",
         "h": "frontera de más junto a h",
         "cc": "frontera consonántica de más"}
FALTA = {"vv": "fusionó un hiato en diptongo",
         "h": "frontera junto a h omitida",
         "cc": "frontera consonántica omitida"}


# ---------------------------------------------------------------- utilidades
def sils(s):
    return [x for x in C.norm(s, "silabeo").split("-") if x]


def fronteras(ss):
    pos, acum = set(), 0
    for x in ss[:-1]:
        acum += len(x)
        pos.add(acum)
    return pos


def tipo_frontera(txt, b):
    izq, der = txt[b - 1], txt[b]
    if "h" in (izq, der):
        return "h"
    if izq in VOC and der in VOC:
        return "vv"
    return "cc"


def idx_ton(ss, t):
    t = C.norm(t, "tonica")
    for i, x in enumerate(ss):
        if x == t:
            return i
    return None


def tipo_acento(ss, i):
    if len(ss) == 1:
        return "monosílaba"
    return {0: "aguda", 1: "grave", 2: "esdrújula"}.get(len(ss) - 1 - i, "sobresdrújula")


# ---------------------------------------------------------- clasificación
def errores_silabeo(gold_ss, llm_ss):
    if gold_ss == llm_ss:
        return []
    gt, lt = "".join(gold_ss), "".join(llm_ss)
    if gt != lt:
        return ["alteró las letras o tildes de la palabra"]
    extra = sorted(fronteras(llm_ss) - fronteras(gold_ss))
    falta = sorted(fronteras(gold_ss) - fronteras(llm_ss))
    etiquetas = []
    for e in list(extra):                      # fronteras corridas una letra (cier-re / cie-rre)
        for m in list(falta):
            te, tm = tipo_frontera(gt, e), tipo_frontera(gt, m)
            if abs(e - m) == 1 and te != "vv" and tm != "vv":
                etiquetas.append("frontera junto a h desplazada" if "h" in (te, tm)
                                 else "frontera consonántica desplazada")
                extra.remove(e)
                falta.remove(m)
                break
    etiquetas += [EXTRA[tipo_frontera(gt, e)] for e in extra]
    etiquetas += [FALTA[tipo_frontera(gt, m)] for m in falta]
    return sorted(set(etiquetas))


def errores_tonica(gold_ss, gold_t, llm_ss, llm_t):
    if C.norm(gold_t, "tonica") == C.norm(llm_t, "tonica"):
        return []
    li = idx_ton(llm_ss, llm_t)
    if li is None:
        return ["la tónica no es una sílaba de su propio silabeo"]
    if llm_ss != gold_ss:
        return ["tónica errada y silabeo distinto al oro (doble error)"]
    gi = idx_ton(gold_ss, gold_t)
    if gi is None:
        return ["tónica errada (silabeo correcto)"]
    return [f"palabra {tipo_acento(gold_ss, gi)} marcada como {tipo_acento(llm_ss, li)}"]


def errores_pretonica(gold_ss, gold_t, gold_p, llm_ss, llm_t, llm_p):
    gp, lp = C.norm(gold_p, "pretonica"), C.norm(llm_p, "pretonica")
    if gp == lp:
        return []
    sil_ok = gold_ss == llm_ss
    ton_ok = C.norm(gold_t, "tonica") == C.norm(llm_t, "tonica")
    if sil_ok and ton_ok:
        if gp == "—":
            return ["inventó una pretónica (la tónica es la primera sílaba)"]
        if lp == "—":
            return ["omitió la pretónica (dijo que no había)"]
        return ["eligió otra sílaba como pretónica (silabeo y tónica correctos)"]
    li = idx_ton(llm_ss, llm_t)
    if li is not None:
        esperada = llm_ss[li - 1] if li > 0 else "—"
        if lp != esperada:
            return ["pretónica incoherente con la tónica que marcó el propio modelo"]
    return ["pretónica errada por arrastre de un error previo (silabeo o tónica)"]


# ------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--detalle",
        default=os.path.join("prueba_1", "data", "processed", "comparacion_detalle.csv")
    )
    ap.add_argument(
        "--corpus",
        default=os.path.join("prueba_1", "data", "raw", "corpus_silabeo_204.xlsx")
    )
    ap.add_argument(
        "--salida",
        default=os.path.join("prueba_1", "data", "processed", "errores_detalle.csv")
    )
    a = ap.parse_args()

    if not os.path.exists(a.detalle):
        raise SystemExit(f"No encuentro el archivo de comparación: {a.detalle}")

    if not os.path.exists(a.corpus):
        raise SystemExit(f"No encuentro el corpus: {a.corpus}")

    print(f"Comparación: {a.detalle}")
    print(f"Corpus: {a.corpus}")
    print(f"Salida: {a.salida}")

    oro = C.cargar_oro(a.corpus)

    with open(a.detalle, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))

    cuentas = defaultdict(Counter)
    respondidas = Counter()
    por_palabra = defaultdict(lambda: {"n": 0, "err": 0, "malas": Counter()})
    detalle, base_dif = [], []

    for r in filas:
        g = oro.get(r["palabra"])
        if g is None or r["respondida"] != "1":
            continue

        gs, ls = sils(g["silabeo"]), sils(r["silabeo_llm"])
        e_s = errores_silabeo(gs, ls)
        e_t = errores_tonica(gs, g["tonica"], ls, r["tonica_llm"])
        e_p = errores_pretonica(gs, g["tonica"], g["pretonica"], ls, r["tonica_llm"], r["pretonica_llm"])
        es_base = r["sistema"] == "silabeador-reglas"

        if es_base:
            if e_s or e_t or e_p:
                base_dif.append((r["palabra"], g, r))
            continue

        clave = (r["sistema"], r["condicion"])
        respondidas[clave] += 1

        for campo, etiquetas in (("silabeo", e_s), ("tonica", e_t), ("pretonica", e_p)):
            for e in etiquetas:
                cuentas[clave][(campo, e)] += 1

        pp = por_palabra[r["palabra"]]
        pp["n"] += 1

        if e_s or e_t or e_p:
            pp["err"] += 1
            detalle.append({
                "sistema": r["sistema"], "condicion": r["condicion"], "repeticion": r["repeticion"],
                "palabra": r["palabra"], "categoria": g["cat"],
                "oro_silabeo": g["silabeo"], "llm_silabeo": r["silabeo_llm"],
                "oro_tonica": g["tonica"], "llm_tonica": r["tonica_llm"],
                "oro_pretonica": g["pretonica"], "llm_pretonica": r["pretonica_llm"],
                "errores_silabeo": " | ".join(e_s), "errores_tonica": " | ".join(e_t),
                "errores_pretonica": " | ".join(e_p)
            })

        if e_s:
            pp["malas"][C.norm(r["silabeo_llm"], "silabeo")] += 1

    print("=== Discrepancias del silabeador por reglas con el patrón de oro ===")
    if not base_dif:
        print("  (ninguna)")

    for pal, g, r in base_dif:
        print(f"  {pal}: oro = {g['silabeo']} | tónica {g['tonica']} | pretónica {g['pretonica']}"
              f"   vs   script = {r['silabeo_llm']} | tónica {r['tonica_llm']} | pretónica {r['pretonica_llm']}")

    if base_dif:
        print("  -> Revisá en cada caso si el error está en el patrón de oro o en el script.")

    modelos = sorted({s for s, _ in respondidas})
    nombres = {
        "silabeo": "ERRORES DE SILABEO",
        "tonica": "ERRORES DE TÓNICA",
        "pretonica": "ERRORES DE PRETÓNICA"
    }

    for m in modelos:
        conds = [c for c in ("minima", "reglas") if (m, c) in respondidas]
        print(f"\n{'=' * 100}\nModelo: {m}   (respuestas analizadas: "
              + ", ".join(f"{c} {respondidas[(m, c)]}" for c in conds) + ")\n" + "=" * 100)

        for campo, titulo in nombres.items():
            etiquetas = sorted(
                {e for c in conds for (cp, e) in cuentas[(m, c)] if cp == campo},
                key=lambda e: -sum(cuentas[(m, c)][(campo, e)] for c in conds)
            )
            print(f"\n{titulo}   (n respuestas con ese error y % sobre las respondidas)")
            print(f"  {'':<68}" + "".join(f"{c:>16}" for c in conds))

            if not etiquetas:
                print("  (sin errores)")

            for e in etiquetas:
                celdas = []
                for c in conds:
                    n = cuentas[(m, c)][(campo, e)]
                    celdas.append(f"{n} ({100 * n / respondidas[(m, c)]:.1f}%)")
                print(f"  {e:<68}" + "".join(f"{x:>16}" for x in celdas))

    print(f"\n{'=' * 100}\nPalabras con más errores (todas las respuestas de los modelos juntas)\n{'=' * 100}")
    ranking = sorted(
        por_palabra.items(),
        key=lambda kv: -kv[1]["err"] / max(kv[1]["n"], 1)
    )[:15]

    print(f"  {'palabra':<14}{'categoría':<16}{'oro':<18}{'con error':>10}   silabeo incorrecto más frecuente")

    for pal, d in ranking:
        g = oro[pal]
        mala = d["malas"].most_common(1)
        print(f"  {pal:<14}{g['cat']:<16}{g['silabeo']:<18}{d['err']:>4}/{d['n']:<5}   "
              f"{mala[0][0] + ' (x' + str(mala[0][1]) + ')' if mala else '(solo tónica/pretónica)'}")

    os.makedirs(os.path.dirname(a.salida), exist_ok=True)

    with open(a.salida, "w", newline="", encoding="utf-8-sig") as f:
        campos = [
            "sistema", "condicion", "repeticion", "palabra", "categoria",
            "oro_silabeo", "llm_silabeo", "oro_tonica", "llm_tonica",
            "oro_pretonica", "llm_pretonica",
            "errores_silabeo", "errores_tonica", "errores_pretonica"
        ]
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(detalle)

    print(f"\nDetalle de cada respuesta con error en {a.salida}")


if __name__ == "__main__":
    main()