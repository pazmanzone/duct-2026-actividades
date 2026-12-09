#!/usr/bin/env python3
"""Analiza respuestas few-shot: métricas estrictas, errores y posible transferencia de patrones."""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[4]
CAMPOS = ("silabeo", "tonica", "pretonica")
VOCALES = set("aeiouü")


def quitar_tildes(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", str(s).casefold())
        if unicodedata.category(c) != "Mn"
    )


def norm(s: str) -> str:
    s = quitar_tildes(str(s or "")).strip().lower()
    s = re.sub(r"\s+", "", s)
    s = s.replace("–", "-").replace("—", "—")
    return s


def localizar_corpus(ruta: str | None) -> Path:
    if ruta:
        p = Path(ruta)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            raise FileNotFoundError(p)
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
    raise FileNotFoundError("No se encontró el corpus; indicá --corpus.")


def cargar_oro(ruta: Path) -> list[dict]:
    wb = load_workbook(ruta, read_only=True, data_only=True)
    ws = wb["Corpus"] if "Corpus" in wb.sheetnames else wb.active
    rows = ws.iter_rows(values_only=True)
    headers = [str(x).strip() if x is not None else "" for x in next(rows)]
    idx = {h: i for i, h in enumerate(headers)}
    requeridas = ["Palabra", "Silabeo", "Sílaba tónica", "Sílaba pretónica"]
    if not all(x in idx for x in requeridas):
        raise ValueError(f"Faltan columnas del patrón de oro: {requeridas}")
    out, seen = [], set()
    for row in rows:
        word = row[idx["Palabra"]] if idx["Palabra"] < len(row) else None
        if not word:
            continue
        word = str(word).strip()
        key = word.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": f"{len(out)+1:03d}",
            "palabra": word,
            "silabeo": str(row[idx["Silabeo"]] or "").strip(),
            "tonica": str(row[idx["Sílaba tónica"]] or "").strip(),
            "pretonica": str(row[idx["Sílaba pretónica"]] or "—").strip() or "—",
        })
    return out


def parsear_respuesta(raw: str) -> tuple[dict, int]:
    """Devuelve respuestas indexadas por id y cantidad de objetos JSON ilegibles."""
    encontrados = {}
    invalidos = 0
    for bloque in re.findall(r"\{[^{}]*\}", raw or ""):
        try:
            d = json.loads(bloque)
        except json.JSONDecodeError:
            invalidos += 1
            continue
        if "id" not in d:
            continue
        encontrados[str(d["id"]).strip()] = d
    return encontrados, invalidos


def pares_vocalicos(palabra: str) -> list[tuple[str, str, bool, int, int]]:
    """Pares vocálicos contiguos o separados solo por h; conserva índices de letras."""
    w = quitar_tildes(palabra)
    vocales = [i for i, c in enumerate(w) if c in VOCALES]
    pares = []
    for a, b in zip(vocales, vocales[1:]):
        entre = w[a + 1:b]
        if entre == "" or entre == "h":
            pares.append((w[a], w[b], entre == "h", a, b))
    return pares


def relacion_en_silabeo(palabra: str, silabeo: str, i: int, j: int) -> bool | None:
    """True si las dos vocales quedan en la misma sílaba; None si no se puede alinear."""
    partes = [quitar_tildes(x) for x in str(silabeo).split("-") if x]
    reconstruida = "".join(partes)
    original = quitar_tildes(palabra)
    if reconstruida != original:
        return None
    indices = []
    cursor = 0
    for n, parte in enumerate(partes):
        indices.extend([n] * len(parte))
        cursor += len(parte)
    if i >= len(indices) or j >= len(indices):
        return None
    return indices[i] == indices[j]


def firma_ejemplos(ejemplos_path: Path) -> list[dict]:
    datos = json.loads(ejemplos_path.read_text(encoding="utf-8"))
    firmas = []
    for e in datos["ejemplos"]:
        for v1, v2, h, i, j in pares_vocalicos(e["palabra"]):
            rel = relacion_en_silabeo(e["palabra"], e["silabeo"], i, j)
            if rel is not None:
                firmas.append({
                    "id": e["id"], "palabra": e["palabra"],
                    "fenomeno": e["fenomeno"],
                    "par": (v1, v2, h), "misma_silaba": rel,
                })
    return firmas


def posibles_copias(palabra: str, silabeo_pred: str, silabeo_oro: str,
                    firmas: list[dict]) -> list[str]:
    alertas = []
    for v1, v2, h, i, j in pares_vocalicos(palabra):
        pred = relacion_en_silabeo(palabra, silabeo_pred, i, j)
        oro = relacion_en_silabeo(palabra, silabeo_oro, i, j)
        if pred is None or oro is None or pred == oro:
            continue
        for f in firmas:
            if f["par"] == (v1, v2, h) and f["misma_silaba"] == pred:
                alertas.append(
                    f'{f["id"]}:{f["palabra"]} ({v1}{"h" if h else ""}{v2})'
                )
    return sorted(set(alertas))


def posicion_tonica(silabeo: str, tonica: str) -> int | None:
    partes = [norm(x) for x in str(silabeo).split("-") if x]
    t = norm(tonica)
    posiciones = [i for i, x in enumerate(partes) if x == t]
    if not posiciones:
        return None
    return len(partes) - 1 - posiciones[-1]


def escribir_csv(path: Path, filas: list[dict]) -> None:
    if not filas:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


def analizar_archivo(path: Path, oro: list[dict], firmas: list[dict]) -> tuple[list[dict], list[dict]]:
    detalles, resumen = [], []
    with path.open(encoding="utf-8") as f:
        registros = [json.loads(line) for line in f if line.strip()]

    for reg in registros:
        if reg.get("experimento") != "fewshot":
            continue
        if reg.get("estado") != "exito" or not reg.get("respuesta_raw"):
            resumen.append({
                "archivo": path.name, "modelo": reg.get("nombre_modelo", ""),
                "condicion": reg.get("condicion", ""),
                "repeticion": reg.get("repeticion", ""),
                "estado": reg.get("estado", "sin_respuesta"),
                "n_respondidas": 0, "n_estrictas": 0, "exactitud_estricta_pct": "",
                "ids_duplicados": 0, "json_invalidos": "",
            })
            continue

        resp, invalidos = parsear_respuesta(reg["respuesta_raw"])
        n_duplicados = 0
        # El parser conserva la última respuesta por ID; detectar duplicados aparte.
        ids_raw = re.findall(r'"id"\s*:\s*"([^"]+)"', reg["respuesta_raw"])
        n_duplicados = len(ids_raw) - len(set(ids_raw))
        aciertos = defaultdict(int)
        n_respondidas = 0

        for g in oro:
            r = resp.get(g["id"])
            fila = {
                "run_id": reg.get("run_id", ""),
                "modelo": reg.get("nombre_modelo", ""),
                "condicion": reg.get("condicion", ""),
                "repeticion": reg.get("repeticion", ""),
                "semilla": reg.get("semilla", ""),
                "id": g["id"],
                "palabra": g["palabra"],
                "respondida": int(r is not None),
                "palabra_devuelta": r.get("palabra", "") if r else "",
                "palabra_alterada": int(
                    r is not None and norm(r.get("palabra", "")) != norm(g["palabra"])
                ),
                "silabeo_oro": g["silabeo"],
                "tonica_oro": g["tonica"],
                "pretonica_oro": g["pretonica"],
            }
            for campo in CAMPOS:
                valor = str(r.get(campo, "")) if r else ""
                fila[f"{campo}_modelo"] = valor
                fila[f"{campo}_ok"] = int(r is not None and norm(valor) == norm(g[campo]))
            fila["estricta_ok"] = int(all(fila[f"{c}_ok"] for c in CAMPOS))
            oro_pos = posicion_tonica(g["silabeo"], g["tonica"])
            pred_pos = posicion_tonica(r.get("silabeo", ""), r.get("tonica", "")) if r else None
            fila["tonica_pos_ok"] = int(pred_pos is not None and pred_pos == oro_pos)
            alertas = posibles_copias(
                g["palabra"], r.get("silabeo", "") if r else "",
                g["silabeo"], firmas
            )
            fila["posible_copia_patron"] = int(bool(alertas))
            fila["ejemplo_patron"] = "; ".join(alertas)
            if r is not None:
                n_respondidas += 1
            for campo in ("silabeo", "tonica", "pretonica", "estricta", "tonica_pos"):
                aciertos[campo] += fila[f"{campo}_ok"] if campo in CAMPOS else fila.get(f"{campo}_ok", 0)
            detalles.append(fila)

        n = len(oro)
        resumen.append({
            "archivo": path.name,
            "run_id": reg.get("run_id", ""),
            "modelo": reg.get("nombre_modelo", ""),
            "condicion": reg.get("condicion", ""),
            "repeticion": reg.get("repeticion", ""),
            "semilla": reg.get("semilla", ""),
            "n_muestra": n,
            "n_respondidas": n_respondidas,
            "n_faltantes": n - n_respondidas,
            "n_palabra_alterada": sum(x["palabra_alterada"] for x in detalles[-n:]),
            "n_estrictas": sum(x["estricta_ok"] for x in detalles[-n:]),
            "exactitud_estricta_pct": round(100 * sum(x["estricta_ok"] for x in detalles[-n:]) / n, 2) if n else "",
            "silabeo_pct": round(100 * sum(x["silabeo_ok"] for x in detalles[-n:]) / n, 2) if n else "",
            "tonica_pct": round(100 * sum(x["tonica_ok"] for x in detalles[-n:]) / n, 2) if n else "",
            "pretonica_pct": round(100 * sum(x["pretonica_ok"] for x in detalles[-n:]) / n, 2) if n else "",
            "tonica_pos_pct": round(100 * sum(x["tonica_pos_ok"] for x in detalles[-n:]) / n, 2) if n else "",
            "n_posible_copia_patron": sum(x["posible_copia_patron"] for x in detalles[-n:]),
            "ids_duplicados": n_duplicados,
            "json_invalidos": invalidos,
            "estado": "analizado",
        })
    return detalles, resumen


def main() -> None:
    ap = argparse.ArgumentParser(description="Analiza las corridas few-shot.")
    ap.add_argument("--corpus")
    ap.add_argument("--archivo", help="JSONL específico; por defecto analiza todos los fewshot_*.jsonl.")
    args = ap.parse_args()

    corpus = localizar_corpus(args.corpus)
    oro = cargar_oro(corpus)
    firmas = firma_ejemplos(Path(__file__).resolve().parent / "ejemplos_fewshot.json")
    carpeta = ROOT / "outputs" / "api" / "corrida_08_fewshot"
    archivos = [Path(args.archivo)] if args.archivo else sorted(carpeta.glob("fewshot_*.jsonl"))
    if not archivos:
        raise SystemExit(f"No hay archivos fewshot_*.jsonl en {carpeta}")

    todos_detalles, todos_resumen = [], []
    for path in archivos:
        if not path.is_absolute():
            path = ROOT / path
        d, r = analizar_archivo(path, oro, firmas)
        todos_detalles.extend(d)
        todos_resumen.extend(r)

    salida = ROOT / "data" / "processed" / "fewshot"
    salida.mkdir(parents=True, exist_ok=True)
    escribir_csv(salida / "fewshot_detalle_errores.csv", todos_detalles)
    escribir_csv(salida / "fewshot_resumen_condiciones.csv", todos_resumen)

    print("Corpus:", corpus)
    print("Palabras únicas:", len(oro))
    print("Corridas analizadas:", len(archivos))
    print("Registros de evaluación:", len(todos_detalles))
    print("Detalle:", salida / "fewshot_detalle_errores.csv")
    print("Resumen:", salida / "fewshot_resumen_condiciones.csv")
    print("\nLa detección de copia es heurística: marca posibles transferencias cuando")
    print("un par vocálico recibe el patrón del ejemplo y ese patrón contradice el oro.")


if __name__ == "__main__":
    main()
