#!/usr/bin/env python3
"""
Pruebas de significación sobre comparacion_detalle.csv (sin librerías externas).

Requisito: haber corrido antes `python comparar.py`.
Uso:       python significancia.py

1) Intervalos de confianza del 95 % por bootstrap para cada medida de la Tabla 1:
   se remuestrean las 200 palabras con reposición (2000 veces) y se toman los percentiles 2,5 y 97,5.
   La medida de cada palabra es el promedio de sus 3 repeticiones, igual que en la Tabla 1.

2) Prueba de McNemar exacta (pareada) entre pares de sistemas sobre la exactitud estricta.
   La respuesta de cada palabra es el voto mayoritario de las 3 repeticiones
   (acierta si acierta en al menos 2 de 3). Se comparan:
     - las dos condiciones (mínima y reglas) de un mismo modelo;
     - los dos modelos en una misma condición.
"""
import argparse
import csv
import random
import re
from collections import defaultdict
from math import comb

METRICAS = [("silabeo_ok", "Silabeo"), ("tonica_ok", "Tónica"), ("pretonica_ok", "Pretón."),
            ("estricta_ok", "Estricta"), ("tonica_pos_ok", "Tón.pos.")]
BASE = "silabeador-reglas"


def leer(ruta):
    """(sistema, condición) -> palabra -> lista de filas (una por repetición)."""
    datos = defaultdict(lambda: defaultdict(list))
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            datos[(r["sistema"], r["condicion"])][r["palabra"]].append(r)
    return datos


def mcnemar_exacto(b, c):
    """p-valor bilateral exacto. b = solo A acierta, c = solo B acierta."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def voto(filas, campo):
    """Voto mayoritario de las repeticiones (empate = no acierta)."""
    return int(2 * sum(int(r[campo]) for r in filas) > len(filas))


def ic_bootstrap(valores, n_boot, rng):
    n = len(valores)
    medias = sorted(sum(valores[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return medias[int(0.025 * n_boot)], medias[int(0.975 * n_boot) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detalle", default="comparacion_detalle.csv")
    ap.add_argument("--medida", default="estricta_ok", help="medida para McNemar (por defecto, exactitud estricta)")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--semilla", type=int, default=1)
    a = ap.parse_args()

    datos = leer(a.detalle)
    sistemas = [k for k in datos if k[0] != BASE]
    rng = random.Random(a.semilla)

    # ---------------------------------------------------------------- bootstrap
    print(f"Exactitud (%) con intervalo de confianza del 95 % por bootstrap ({a.boot} remuestreos de las palabras)\n")
    print(f"{'Sistema':<14}{'Cond.':<8}" + "".join(f"{nombre:>22}" for _, nombre in METRICAS))
    for sis, cond in sorted(sistemas):
        palabras = datos[(sis, cond)]
        celdas = []
        for campo, _ in METRICAS:
            vals = [sum(int(r[campo]) for r in filas) / len(filas) for filas in palabras.values()]
            media = 100 * sum(vals) / len(vals)
            lo, hi = ic_bootstrap(vals, a.boot, rng)
            celdas.append(f"{media:.1f} [{100 * lo:.1f}-{100 * hi:.1f}]")
        print(f"{sis:<14}{cond:<8}" + "".join(f"{c:>22}" for c in celdas))

    # ------------------------------------------------------------------ McNemar
    def partir(nombre):
        """'gemma4-26b-apiv1' -> ('gemma4-26b', 'apiv1'); sin sufijo -> (nombre, '')."""
        m = re.match(r"^(.*?)-(chat|apiv\d+)$", nombre)
        return (m.group(1), m.group(2)) if m else (nombre, "")

    pares = []
    modelos = sorted({s for s, _ in sistemas})
    for m in modelos:                       # mínima contra reglas dentro de cada modelo
        if (m, "minima") in datos and (m, "reglas") in datos:
            pares.append(((m, "minima"), (m, "reglas")))
    for cond in ("minima", "reglas"):       # mismo modelo en distintas versiones, o mismos versión en distintos modelos
        for i, m1 in enumerate(modelos):
            for m2 in modelos[i + 1:]:
                (b1, v1), (b2, v2) = partir(m1), partir(m2)
                if (b1 == b2 or v1 == v2) and (m1, cond) in datos and (m2, cond) in datos:
                    pares.append(((m1, cond), (m2, cond)))

    print(f"\nPrueba de McNemar exacta sobre '{a.medida}' (voto mayoritario de las repeticiones por palabra)\n")
    print(f"{'A':<32}{'B':<32}{'Solo A acierta':>16}{'Solo B acierta':>16}{'Ambas':>8}{'Ninguna':>9}{'p':>10}")
    for A, B in pares:
        comunes = sorted(set(datos[A]) & set(datos[B]))
        va = [voto(datos[A][p], a.medida) for p in comunes]
        vb = [voto(datos[B][p], a.medida) for p in comunes]
        b_ = sum(x and not y for x, y in zip(va, vb))
        c_ = sum(y and not x for x, y in zip(va, vb))
        ambas = sum(x and y for x, y in zip(va, vb))
        ninguna = sum((not x) and (not y) for x, y in zip(va, vb))
        p = mcnemar_exacto(b_, c_)
        print(f"{A[0] + '/' + A[1]:<32}{B[0] + '/' + B[1]:<32}{b_:>16}{c_:>16}{ambas:>8}{ninguna:>9}{p:>10.4f}")

    print("\nNota: se hacen varias comparaciones sobre las mismas palabras; con p cercano a 0,05 conviene")
    print("leer el resultado con cautela (sin corrección por comparaciones múltiples).")


if __name__ == "__main__":
    main()
