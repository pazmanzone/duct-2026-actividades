#!/usr/bin/env python3
"""
Convierte el JSONL que genera enviar.py en archivos .txt con el formato que lee comparar.py:
    <modelo>_<condicion>_rep<N>.txt   (los 4 lotes de una ejecución, en orden)

Uso:
    python jsonl_a_txt.py                      # toma el .jsonl más reciente de respuestas/api
    python jsonl_a_txt.py ruta\\archivo.jsonl   # o uno en particular
    python jsonl_a_txt.py --sufijo apiv1 --salida respuestas_todas   # agrega -apiv1 al nombre del modelo
Luego:
    python comparar.py --respuestas respuestas_api --salida comparacion_detalle_api.csv

Si no reconoce los nombres de los campos del JSONL, imprime los que encontró para ajustar CLAVES.
"""
import argparse
import glob
import json
import os
import re
from collections import defaultdict

# nombres posibles de cada campo en el JSONL (se usa el primero que aparezca)
CLAVES = {
    "modelo": ["modelo", "model"],
    "condicion": ["condicion", "condición", "condition"],
    "lote": ["lote", "batch", "lote_id"],
    "repeticion": ["repeticion", "repetición", "rep", "repetition"],
    "respuesta": ["respuesta_raw", "respuesta_cruda", "respuesta", "response", "content", "texto"],
}


def buscar(d, campo):
    for k in CLAVES[campo]:
        if k in d:
            return d[k]
    raise KeyError(campo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", nargs="?")
    ap.add_argument("--salida", default="respuestas_api")
    ap.add_argument("--sufijo", default="", help="se agrega al nombre del modelo (p. ej. apiv1)")
    a = ap.parse_args()

    ruta = a.jsonl
    if not ruta:
        cand = sorted(glob.glob(os.path.join("respuestas", "api", "*.jsonl")), key=os.path.getmtime)
        if not cand:
            raise SystemExit("No encontré ningún .jsonl en respuestas\\api. Indicá la ruta como argumento.")
        ruta = cand[-1]
    print("Leyendo:", ruta)

    grupos = defaultdict(list)       # (modelo, condicion, rep) -> [(lote, texto)]
    leidas = saltadas = truncadas = 0
    with open(ruta, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            if not linea.strip():
                continue
            d = json.loads(linea)
            try:
                modelo, cond = str(buscar(d, "modelo")), str(buscar(d, "condicion"))
                lote, rep = buscar(d, "lote"), buscar(d, "repeticion")
                texto = buscar(d, "respuesta")
            except KeyError as e:
                raise SystemExit(f"Línea {n}: no encuentro el campo {e}. Campos del JSONL: {list(d.keys())}\n"
                                 "Ajustá el diccionario CLAVES al principio de este script.")
            if d.get("finish_reason") not in (None, "stop"):
                truncadas += 1   # p. ej. 'length': la respuesta se cortó
            if d.get("error") or not isinstance(texto, str) or not texto.strip():
                saltadas += 1
                continue
            modelo = re.sub(r"[^\w.\-]", "-", modelo.split("/")[-1])   # vllm/gemma4-26b -> gemma4-26b
            if a.sufijo:
                modelo += "-" + a.sufijo
            grupos[(modelo, cond, int(rep))].append((int(lote), texto))
            leidas += 1

    os.makedirs(a.salida, exist_ok=True)
    for (modelo, cond, rep), partes in sorted(grupos.items()):
        nombre = f"{modelo}_{cond}_rep{rep}.txt"
        with open(os.path.join(a.salida, nombre), "w", encoding="utf-8") as f:
            f.write("\n".join(t for _, t in sorted(partes)) + "\n")
    print(f"{leidas} respuestas ({saltadas} saltadas) -> {len(grupos)} archivos en {a.salida}\\")
    if truncadas:
        print(f"ATENCIÓN: {truncadas} respuestas con finish_reason distinto de 'stop' (posible corte por largo).")


if __name__ == "__main__":
    main()
