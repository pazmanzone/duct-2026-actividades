#!/usr/bin/env python3
"""
Compara contra el patrón de oro (csv o xlsx):
  - el silabeador por reglas (línea base)
  - las respuestas pegadas del LLM, guardadas en la carpeta 'respuestas/' con el nombre
        <modelo>_<condicion>_rep<N>.txt     p. ej.  llama8b_minima_rep1.txt
    (cada archivo contiene las respuestas de todos los lotes, una línea JSON por palabra)

Uso:  python comparar.py
"""
import argparse, csv, glob, json, os, re
from collections import defaultdict
import silabeador_compacto as base

CAMPOS = ["silabeo", "tonica", "pretonica"]


def norm(v, campo):
    v = re.sub(r"\s+", "", str(v)).lower()
    if campo == "silabeo":
        return re.sub(r"[–—·•.]", "-", v)
    return "—" if v in {"", "-", "—", "–", "ninguna", "none", "null", "n/a"} else v


def categoria(tipo):
    t = tipo.lower()
    if "triptongo" in t: return "triptongo"
    if "diptongo con h" in t: return "diptongo con h"
    if "con h" in t: return "hiato con h"
    if "acentual" in t: return "hiato acentual"
    if "hiato" in t: return "hiato"
    return "diptongo"


def cargar_oro(ruta):
    """Lee el patrón de oro desde un .csv (sin dependencias) o un .xlsx (requiere openpyxl).
    Ignora filas vacías o incompletas."""
    if ruta.lower().endswith(".csv"):
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            muestra = f.readline()
            f.seek(0)
            sep = ";" if muestra.count(";") > muestra.count(",") else ","   # Excel en español guarda con ";"
            filas = list(csv.reader(f, delimiter=sep))[1:]
    else:
        from openpyxl import load_workbook

        def leer(r):
            return list(load_workbook(r, read_only=True)["Corpus"].iter_rows(min_row=2, values_only=True))
        try:
            filas = leer(ruta)
        except PermissionError:   # archivo abierto en Excel o bloqueado por OneDrive: probar con una copia
            import os, shutil, tempfile
            tmp = os.path.join(tempfile.gettempdir(), "corpus_copia_temporal.xlsx")
            try:
                shutil.copyfile(ruta, tmp)
                filas = leer(tmp)
                print("(El archivo estaba bloqueado; se leyó una copia temporal)")
            except (PermissionError, OSError):
                raise SystemExit(f"No se puede abrir {ruta}: está bloqueado. Cerralo en Excel "
                                 "(o pausá la sincronización de OneDrive) y volvé a correr el script.")
    oro, vistas, ignoradas = {}, set(), 0
    for f in filas:
        f = list(f) + [None] * 7
        _, pal, sil, ton, pre, _, tipo = f[:7]
        if not pal or not str(pal).strip() or not sil or not ton:
            ignoradas += 1
            continue
        pal = str(pal).strip()
        if pal.lower() in vistas:
            continue
        vistas.add(pal.lower())
        oro[pal.lower()] = {"silabeo": str(sil), "tonica": str(ton), "pretonica": str(pre or "—"),
                            "cat": categoria(str(tipo or ""))}
    if ignoradas:
        print(f"(Se ignoraron {ignoradas} filas vacías o incompletas del corpus)")
    return oro


def leer_respuestas(ruta):
    """Devuelve {palabra: {silabeo, tonica, pretonica}} a partir de las líneas JSON del txt."""
    out = {}
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    for bloque in re.findall(r"\{[^{}]*\}", texto):
        try:
            d = json.loads(bloque)
        except json.JSONDecodeError:
            continue
        if "palabra" in d and all(c in d for c in CAMPOS):
            out.setdefault(str(d["palabra"]).strip().lower(), {c: str(d[c]) for c in CAMPOS})
    return out


def fronteras(silabeo):
    s = norm(silabeo, "silabeo").split("-")
    pos, acum = set(), 0
    for x in s[:-1]:
        acum += len(x)
        pos.add(acum)
    return pos


def pos_tonica(silabeo, tonica):
    """Posición de la tónica contada desde el final: 0 aguda, 1 grave, 2 esdrújula.
    Devuelve None si la tónica no coincide con ninguna sílaba de su propio silabeo."""
    s = norm(silabeo, "silabeo").split("-")
    t = norm(tonica, "tonica")
    idx = [i for i, x in enumerate(s) if x == t]
    return len(s) - 1 - idx[-1] if idx else None


def evaluar(resp, oro):
    """Una fila por palabra con aciertos; las palabras sin respuesta cuentan como error."""
    filas = []
    for pal, g in oro.items():
        r = resp.get(pal)
        fila = {"palabra": pal, "cat": g["cat"], "respondida": int(r is not None)}
        for c in CAMPOS:
            fila[f"{c}_llm"] = r[c] if r else ""
            fila[f"{c}_ok"] = int(bool(r) and norm(r[c], c) == norm(g[c], c))
        # exactitud estricta: los tres campos bien a la vez
        fila["estricta_ok"] = int(all(fila[f"{c}_ok"] for c in CAMPOS))
        # tónica por posición contada desde el final de la palabra
        fila["tonica_pos_ok"] = int(bool(r) and pos_tonica(r["silabeo"], r["tonica"]) == pos_tonica(g["silabeo"], g["tonica"]))
        gf, lf = fronteras(g["silabeo"]), fronteras(r["silabeo"]) if r else set()
        fila["tp"], fila["fp"], fila["fn"] = len(gf & lf), len(lf - gf), len(gf - lf)
        filas.append(fila)
    return filas


def respuestas_base(oro):
    out = {}
    for pal in oro:
        s, t, p = base.analizar(pal)
        out[pal] = {"silabeo": s, "tonica": t, "pretonica": p}
    return out


def pct(x, n):
    return f"{100 * x / n:5.1f}%" if n else "   -  "


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=None, help="csv o xlsx del patrón de oro (por defecto, lo busca solo)")
    ap.add_argument("--respuestas", default="respuestas")
    ap.add_argument("--salida", default="comparacion_detalle.csv")
    a = ap.parse_args()

    if a.corpus is None:   # busca el patrón de oro en la carpeta: primero .xlsx y después .csv
        candidatos = sorted(glob.glob("corpus*.xlsx")) + sorted(glob.glob("corpus*.csv"))
        if not candidatos:
            raise SystemExit("No encontré el corpus. Poné corpus_silabeo_204.xlsx (o .csv) en esta carpeta "
                             "o indicá la ruta con --corpus.")
        a.corpus = candidatos[0]
    print(f"Corpus: {a.corpus}")
    oro = cargar_oro(a.corpus)
    # sistema -> lista de corridas (cada corrida = lista de filas)
    sistemas = defaultdict(list)
    sistemas[("silabeador-reglas", "-")].append(evaluar(respuestas_base(oro), oro))
    diag = []
    for ruta in sorted(glob.glob(os.path.join(a.respuestas, "*.txt"))):
        m = re.match(r"^(.+)_(minima|reglas)_rep(\d+)\.txt$", os.path.basename(ruta))
        if not m:
            print("Ignorado (nombre no válido):", os.path.basename(ruta)); continue
        resp = leer_respuestas(ruta)
        sobran = [p for p in resp if p not in oro]     # palabras que el modelo devolvió y no están en el oro
        faltan = [p for p in oro if p not in resp]     # palabras del oro sin respuesta
        diag.append((os.path.basename(ruta), sum(p in oro for p in resp), faltan, sobran))
        sistemas[(m.group(1), m.group(2))].append(evaluar(resp, oro))

    N = len(oro)
    print(f"Patrón de oro: {N} palabras\n")
    print("Palabras con respuesta JSON legible, por archivo:")
    for nombre, n, faltan, sobran in diag:
        aviso = "" if n >= N else f"   <-- faltan {N - n}"
        print(f"  {nombre:<34}{n:>4}/{N}{aviso}")
        if faltan or sobran:
            print(f"      faltan {faltan} / el modelo devolvió {sobran}")
    print()
    print(f"{'Sistema':<20}{'Cond.':<8}{'Reps':<6}{'Sílabas':>9}{'Tónica':>9}{'Pretón.':>9}{'Estricta':>10}{'Tón.pos.':>10}{'F1 front.':>11}{'Sin resp.':>11}{'Estable':>9}")
    for (sis, cond), corridas in sistemas.items():
        k = len(corridas)
        acc = {c: sum(f[f"{c}_ok"] for run in corridas for f in run) / k for c in CAMPOS}
        estricta = sum(f["estricta_ok"] for run in corridas for f in run) / k
        tpos = sum(f["tonica_pos_ok"] for run in corridas for f in run) / k
        tp = sum(f["tp"] for run in corridas for f in run)
        fp = sum(f["fp"] for run in corridas for f in run)
        fn = sum(f["fn"] for run in corridas for f in run)
        f1 = 2 * tp / (2 * tp + fp + fn) if (tp + fp + fn) else 0
        sin = sum(1 - f["respondida"] for run in corridas for f in run) / k
        est = "-"
        if k > 1:
            iguales = 0
            for i in range(N):
                triplas = {tuple(norm(run[i][f"{c}_llm"], c) for c in CAMPOS) for run in corridas}
                iguales += len(triplas) == 1 and all(run[i]["respondida"] for run in corridas)
            est = pct(iguales, N)
        print(f"{sis:<20}{cond:<8}{k:<6}{pct(acc['silabeo'], N):>9}{pct(acc['tonica'], N):>9}"
              f"{pct(acc['pretonica'], N):>9}{pct(estricta, N):>10}{pct(tpos, N):>10}"
              f"{100 * f1:>10.1f}%{sin:>11.1f}{est:>9}")

    print("\nPretónica condicionada: correcta entre las respuestas con silabeo y tónica correctos")
    print(f"{'Sistema':<20}{'Cond.':<8}{'Pret. cond.':>12}{'Base (n)':>10}{'Total':>8}")
    for (sis, cond), corridas in sistemas.items():
        base_n = sum(f["silabeo_ok"] and f["tonica_ok"] for run in corridas for f in run)
        ok_n = sum(f["estricta_ok"] for run in corridas for f in run)
        print(f"{sis:<20}{cond:<8}{pct(ok_n, base_n):>12}{base_n:>10}{N * len(corridas):>8}")
    print("\nExactitud solo sobre las palabras que el modelo respondió (separa errores de formato de errores de silabeo)")
    print(f"{'Sistema':<20}{'Cond.':<8}{'Sílabas':>9}{'Tónica':>9}{'Pretón.':>9}{'Respondidas':>13}")
    for (sis, cond), corridas in sistemas.items():
        resp_n = sum(f["respondida"] for run in corridas for f in run)
        vals = [pct(sum(f[f"{c}_ok"] for run in corridas for f in run), resp_n) for c in CAMPOS]
        print(f"{sis:<20}{cond:<8}{vals[0]:>9}{vals[1]:>9}{vals[2]:>9}{resp_n:>8}/{N * len(corridas)}")
    print("\nExactitud por categoría (promedio de repeticiones): silabeo / pretónica")
    cats = sorted({g["cat"] for g in oro.values()})
    print(f"{'Sistema':<20}{'Cond.':<8}" + "".join(f"{c:>20}" for c in cats))
    print(f"{'(n palabras)':<28}" + "".join(f"{sum(g['cat'] == c for g in oro.values()):>20}" for c in cats))
    for (sis, cond), corridas in sistemas.items():
        celdas = []
        for c in cats:
            n = sum(g["cat"] == c for g in oro.values()) * len(corridas)
            s = sum(f["silabeo_ok"] for run in corridas for f in run if f["cat"] == c)
            p = sum(f["pretonica_ok"] for run in corridas for f in run if f["cat"] == c)
            celdas.append(f"{pct(s, n).strip()} / {pct(p, n).strip()}")
        print(f"{sis:<20}{cond:<8}" + "".join(f"{x:>20}" for x in celdas))

    with open(a.salida, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["sistema", "condicion", "repeticion", "palabra", "categoria", "respondida",
                    "silabeo_llm", "tonica_llm", "pretonica_llm", "silabeo_ok", "tonica_ok", "pretonica_ok",
                    "estricta_ok", "tonica_pos_ok"])
        for (sis, cond), corridas in sistemas.items():
            for k, run in enumerate(corridas, 1):
                for r in run:
                    w.writerow([sis, cond, k, r["palabra"], r["cat"], r["respondida"], r["silabeo_llm"],
                                r["tonica_llm"], r["pretonica_llm"], r["silabeo_ok"], r["tonica_ok"], r["pretonica_ok"],
                                r["estricta_ok"], r["tonica_pos_ok"]])
    print(f"\nDetalle por palabra en {a.salida}")


if __name__ == "__main__":
    main()
