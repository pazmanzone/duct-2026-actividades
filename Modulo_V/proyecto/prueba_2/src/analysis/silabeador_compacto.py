import re
import sys

ABIERTAS, CERRADAS, TONICAS = "aeoáéó", "iuü", "íú"
VOCALES = ABIERTAS + CERRADAS + TONICAS
INSEPARABLES = {"pr", "pl", "br", "bl", "fr", "fl", "gr", "gl", "cr", "cl", "tr", "dr"}


def se_une(nucleo, v, sig):
    """¿La vocal v se une al núcleo actual (diptongo/triptongo)?"""
    nucleo = [x for x in nucleo if x != "h"]   # la h intercalada no cuenta para decidir el diptongo
    if v in TONICAS:
        return False
    picos = [x for x in nucleo if x in ABIERTAS + TONICAS]
    if not picos:                       # solo cerradas átonas
        return len(nucleo) == 1 and (v in ABIERTAS or v != nucleo[0])
    if nucleo[-1] not in picos:         # ya tiene cerrada posterior
        return False
    return v in CERRADAS + "y" and not (sig and sig in ABIERTAS)


def silabear(palabra):
    p = palabra.lower().strip()
    # dígrafos como una sola unidad
    t = re.findall(r"ch|ll|rr|(?:qu|gu)(?=[eéií])|.", p)
    # "y" es vocal al final o entre vocal y consonante
    es_v = [x in VOCALES or (x == "y" and (i == len(t) - 1 or (
            i > 0 and t[i - 1] in VOCALES and t[i + 1] not in VOCALES)))
            for i, x in enumerate(t)]

    # agrupar en núcleos vocálicos y bloques de consonantes
    grupos = []
    for i, x in enumerate(t):
        if es_v[i]:
            sig = t[i + 1] if i + 1 < len(t) and es_v[i + 1] else ""
            if grupos and grupos[-1][0] == "V" and se_une(grupos[-1][1], x, sig):
                grupos[-1][1].append(x)
            elif (len(grupos) >= 2 and grupos[-1] == ("C", ["h"]) and grupos[-2][0] == "V"
                  and se_une(grupos[-2][1], x, sig)):
                grupos[-2][1].extend(["h", x])   # la h no impide el diptongo (prohi-bir, ahi-ja-do)
                grupos.pop()
            else:
                grupos.append(("V", [x]))
        elif grupos and grupos[-1][0] == "C":
            grupos[-1][1].append(x)
        else:
            grupos.append(("C", [x]))

    # armar sílabas repartiendo las consonantes
    sil, pendiente = [], []
    for tipo, g in grupos:
        if tipo == "V":
            sil.append("".join(pendiente + g))
            pendiente = []
        elif not sil:
            pendiente = g
        else:
            n = len(g)
            k = 0 if n == 1 else (n - 2 if g[-2] + g[-1] in INSEPARABLES else n - 1)
            sil[-1] += "".join(g[:k])
            pendiente = g[k:]
    if sil:
        sil[-1] += "".join(pendiente)
    return sil


def tonica(sil, palabra):
    """Índice de la sílaba tónica."""
    for i, s in enumerate(sil):
        if any(c in "áéíóú" for c in s):
            return i
    if len(sil) == 1:
        return 0
    p = palabra.lower()
    grave = p[-1] in VOCALES or p[-1] == "n" or (p[-1] == "s" and p[-2] in VOCALES)
    return len(sil) - (2 if grave else 1)


def analizar(palabra):
    sil = silabear(palabra)
    t = tonica(sil, palabra)
    return "-".join(sil), sil[t], sil[t - 1] if t > 0 else "—"


if __name__ == "__main__":
    for w in sys.argv[1:]:
        print(w, *analizar(w), sep=" | ")
