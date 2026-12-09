#!/usr/bin/env python3
"""
Compara las respuestas de la corrida 07 (pseudopalabras) con el oro de
corpus_pseudopalabras.xlsx.

- Lee los JSONL de outputs/api/corrida_07_pseudopalabras/.
- Empareja cada respuesta con su pseudopalabra por ID (P001, P002, ...)
  y controla que la palabra del prompt coincida con la del corpus.
- Agrega como línea base el silabeador propio (silabeador-reglas).
- Genera data/processed/comparaciones/comparacion_detalle_corrida_07_<fecha>.csv
  con las mismas columnas que usa errores.py, así que ese script también
  sirve para estas respuestas.
- No modifica archivos de entrada.

Uso (desde la raíz del proyecto):
    python src/analysis/comparar_pseudo.py
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from proyecto.prueba_2.src.analysis.experimentos.experimento_pseudopalabras.pseudo_comun import (
    BASE,
    CARPETA_COMPARACIONES,
    CARPETA_CORRIDA_PSEUDO,
    leer_pseudo,
    limpiar_categoria,
    normalizar,
    normalizar_campo,
)

try:
    from src.analysis import silabeador_compacto as silabeador_base
except Exception:  # la línea base es opcional
    silabeador_base = None


# ============================================================
# LECTURA DE RESPUESTAS
# ============================================================

def cargar_registros(ruta):
    registros = []

    with ruta.open("r", encoding="utf-8-sig") as archivo:
        for numero, linea in enumerate(archivo, start=1):
            if not linea.strip():
                continue

            try:
                registros.append(json.loads(linea))
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"JSON inválido en {ruta}, línea {numero}: {error}"
                )

    return registros


def obtener_consultas():
    """Consultas exitosas de la corrida; rechaza duplicados exitosos."""
    if not CARPETA_CORRIDA_PSEUDO.exists():
        raise SystemExit(f"No existe la carpeta: {CARPETA_CORRIDA_PSEUDO}")

    archivos = sorted(CARPETA_CORRIDA_PSEUDO.glob("*.jsonl"))

    if not archivos:
        raise SystemExit(f"No hay archivos JSONL en {CARPETA_CORRIDA_PSEUDO}")

    consultas, no_exitosas = {}, []

    for archivo in archivos:
        for registro in cargar_registros(archivo):
            k = (
                registro.get("nombre_modelo"),
                registro.get("condicion"),
                registro.get("lote"),
                registro.get("repeticion"),
            )

            if registro.get("estado") != "exito":
                no_exitosas.append((archivo.name, registro.get("estado"), k))
                continue

            if k in consultas:
                raise ValueError(
                    f"Consulta exitosa duplicada: {k}. Revisar {archivo.name}."
                )

            consultas[k] = registro

    return consultas, no_exitosas


def entrada_json(prompt):
    """Lista JSON que sigue a 'Entrada:' en el prompt."""
    marcador = prompt.rfind("Entrada:")

    if marcador == -1:
        raise ValueError("El prompt no contiene 'Entrada:'.")

    inicio = marcador + len("Entrada:")
    while inicio < len(prompt) and prompt[inicio].isspace():
        inicio += 1

    objeto, _ = json.JSONDecoder().raw_decode(prompt[inicio:])

    if isinstance(objeto, dict):
        objeto = objeto.get("palabras", [])

    return [
        {
            "id": str(item.get("id", "")).strip(),
            "palabra": normalizar(item.get("palabra", "")),
        }
        for item in objeto
        if isinstance(item, dict)
    ]


def interpretar_respuesta(texto):
    """Un objeto JSON por línea (tolera bloques Markdown y listas JSON)."""
    texto = str(texto or "").strip()
    objetos, invalidas = [], []

    if texto.startswith("["):
        try:
            lista = json.loads(texto)
            return [o for o in lista if isinstance(o, dict)], []
        except json.JSONDecodeError:
            pass

    for numero, linea in enumerate(texto.splitlines(), start=1):
        linea = linea.strip()

        if not linea or linea.startswith("```"):
            continue

        try:
            objeto = json.loads(linea)
            if isinstance(objeto, dict):
                objetos.append(objeto)
            else:
                invalidas.append(numero)
        except json.JSONDecodeError:
            invalidas.append(numero)

    return objetos, invalidas


# ============================================================
# EVALUACIÓN
# ============================================================

def evaluar(ref, respuesta):
    """
    Compara con el oro de la pseudopalabra.
    Exactitud estricta = silabeo idéntico al oro, carácter por carácter.
    estricta_ok = silabeo, tónica y pretónica correctos (como en comparar.py).
    """
    if respuesta is None:
        return {
            "respondida": 0,
            "silabeo_ok": None,
            "tonica_ok": None,
            "pretonica_ok": None,
            "estricta_ok": None,
            "silabeo_pylabeador_ok": None,
        }

    silabeo = normalizar_campo(respuesta.get("silabeo", ""))
    tonica = normalizar_campo(respuesta.get("tonica", ""))
    pretonica = normalizar_campo(respuesta.get("pretonica", ""))

    silabeo_ok = int(silabeo == ref["silabeo"])
    tonica_ok = int(tonica == normalizar_campo(ref["tonica"]))
    pretonica_ok = int(pretonica == ref["pretonica"])

    return {
        "respondida": 1,
        "silabeo_ok": silabeo_ok,
        "tonica_ok": tonica_ok,
        "pretonica_ok": pretonica_ok,
        "estricta_ok": int(silabeo_ok and tonica_ok and pretonica_ok),
        "silabeo_pylabeador_ok": int(silabeo == ref["pylabeador"]),
    }


def fila_base(ref, categoria, numero_corrida, sistema, modelo, condicion,
              lote, repeticion, carpeta_prompts, respuesta, palabra_devuelta):
    silabeo = respuesta.get("silabeo", "") if respuesta else ""
    tonica = respuesta.get("tonica", "") if respuesta else ""
    pretonica = respuesta.get("pretonica", "") if respuesta else ""

    return {
        "corrida": numero_corrida,
        "carpeta_prompts": carpeta_prompts,
        "sistema": sistema,
        "modelo": modelo,
        "condicion": condicion,
        "lote": lote,
        "repeticion": repeticion,
        "id": ref["id"],
        "palabra": ref["palabra"],
        "palabra_devuelta": palabra_devuelta,
        "palabra_coincide": (
            int(palabra_devuelta == ref["palabra"])
            if respuesta and palabra_devuelta
            else None
        ),
        "categoria": categoria,
        "acentuacion": ref["acentuacion"],
        "palabra_real_base": ref["base"],
        "silabeo_oro": ref["silabeo"],
        "silabeo_pylabeador": ref["pylabeador"],
        "tonica_oro": ref["tonica"],
        "pretonica_oro": ref["pretonica"],
        "silabeo_llm": silabeo,
        "tonica_llm": tonica,
        "pretonica_llm": pretonica,
        **evaluar(ref, respuesta),
    }


def procesar(pseudo_por_id, categorias):
    consultas, no_exitosas = obtener_consultas()

    print(f"\nConsultas exitosas: {len(consultas)}")
    print(f"Registros no exitosos (error o truncada): {len(no_exitosas)}")

    filas, advertencias = [], []

    for k in sorted(consultas, key=lambda x: (str(x[0]), str(x[1]), x[2], x[3])):
        nombre_modelo, condicion, lote, repeticion = k
        registro = consultas[k]
        etiqueta = f"{nombre_modelo}/{condicion}/lote{lote}/rep{repeticion}"

        esperadas = entrada_json(registro.get("prompt", ""))
        respuestas, invalidas = interpretar_respuesta(
            registro.get("respuesta_raw", "")
        )

        if invalidas:
            advertencias.append(
                f"{etiqueta}: {len(invalidas)} líneas de respuesta inválidas."
            )

        por_id = {}

        for respuesta in respuestas:
            identificador = str(respuesta.get("id", "")).strip()

            if not identificador:
                advertencias.append(f"{etiqueta}: respuesta sin ID.")
                continue

            if identificador in por_id:
                raise ValueError(f"ID repetido {identificador} en {etiqueta}.")

            por_id[identificador] = respuesta

        ids_esperados = {e["id"] for e in esperadas}
        for identificador in por_id:
            if identificador not in ids_esperados:
                advertencias.append(
                    f"{etiqueta}: el modelo devolvió un ID que no estaba "
                    f"en el prompt ({identificador})."
                )

        for elemento in esperadas:
            identificador = elemento["id"]

            if identificador not in pseudo_por_id:
                raise KeyError(
                    f"{etiqueta}: el ID {identificador} no está en el corpus."
                )

            ref = pseudo_por_id[identificador]

            if elemento["palabra"] != ref["palabra"]:
                raise ValueError(
                    f"{etiqueta}: el ID {identificador} es "
                    f"{elemento['palabra']!r} en el prompt pero "
                    f"{ref['palabra']!r} en el corpus. "
                    "Regenerá los prompts o revisá el Excel."
                )

            respuesta = por_id.get(identificador)

            palabra_devuelta = (
                normalizar(respuesta.get("palabra", "")) if respuesta else ""
            )

            filas.append(fila_base(
                ref, categorias[ref["palabra"]], "07", nombre_modelo,
                registro.get("modelo", ""), condicion, lote, repeticion,
                registro.get("carpeta_prompts", ""), respuesta,
                palabra_devuelta,
            ))

    return filas, advertencias


def agregar_linea_base(pseudo, categorias):
    filas = []

    for ref in pseudo:
        silabeo, tonica, pretonica = silabeador_base.analizar(ref["palabra"])

        filas.append(fila_base(
            ref, categorias[ref["palabra"]], "base", BASE, BASE, "base",
            0, 1, "",
            {"silabeo": silabeo, "tonica": tonica, "pretonica": pretonica},
            ref["palabra"],
        ))

    return filas


# ============================================================
# INFORME
# ============================================================

def mostrar_resumen(df):
    for columna in ("respondida", "silabeo_ok", "tonica_ok", "pretonica_ok",
                    "estricta_ok", "silabeo_pylabeador_ok", "palabra_coincide"):
        df[columna] = pd.to_numeric(df[columna], errors="coerce")

    def resumir(grupo):
        return pd.Series({
            "casos": len(grupo),
            "respondidas": int(grupo["respondida"].sum()),
            "silabeo %": round(grupo["silabeo_ok"].mean() * 100, 1),
            "tonica %": round(grupo["tonica_ok"].mean() * 100, 1),
            "pretonica %": round(grupo["pretonica_ok"].mean() * 100, 1),
            "estricta %": round(grupo["estricta_ok"].mean() * 100, 1),
            "palabra alterada": int((grupo["palabra_coincide"] == 0).sum()),
        })

    general = (
        df.groupby(["sistema", "condicion"], dropna=False)
        .apply(resumir, include_groups=False)
        .reset_index()
    )
    for columna in ("casos", "respondidas", "palabra alterada"):
        general[columna] = general[columna].astype(int)

    print("\nRESUMEN GENERAL (pseudopalabras)")
    print("-" * 100)
    print(general.to_string(index=False))

    por_categoria = (
        df.groupby(["sistema", "condicion", "categoria"], dropna=False)
        .apply(
            lambda g: pd.Series({
                "n": len(g),
                "silabeo %": round(g["silabeo_ok"].mean() * 100, 1),
            }),
            include_groups=False,
        )
        .reset_index()
    )
    por_categoria["n"] = por_categoria["n"].astype(int)

    print("\nSILABEO CORRECTO (%) POR CATEGORÍA")
    print("-" * 100)
    print(por_categoria.to_string(index=False))


def main():
    pseudo = leer_pseudo()
    pseudo_por_id = {x["id"]: x for x in pseudo}

    categorias = {
        x["palabra"]: limpiar_categoria(x["categoria_cruda"])
        for x in pseudo
    }

    print(f"Pseudopalabras en el corpus: {len(pseudo)}")

    filas, advertencias = procesar(pseudo_por_id, categorias)

    if silabeador_base is not None:
        filas.extend(agregar_linea_base(pseudo, categorias))
    else:
        advertencias.append(
            "No se pudo importar silabeador_compacto: el CSV no incluye línea base."
        )

    df = pd.DataFrame(filas)

    CARPETA_COMPARACIONES.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    salida = CARPETA_COMPARACIONES / f"comparacion_detalle_corrida_07_{marca}.csv"

    df.to_csv(salida, index=False, encoding="utf-8-sig")

    print(f"\nArchivo generado: {salida}")
    print(f"Filas totales: {len(df)}")

    faltantes = df[(df["sistema"] != BASE) & (df["respondida"] == 0)]
    print(f"Respuestas faltantes: {len(faltantes)}")

    if not faltantes.empty:
        print(
            faltantes[["sistema", "condicion", "lote", "repeticion", "palabra"]]
            .to_string(index=False)
        )

    mostrar_resumen(df)

    if advertencias:
        print("\nADVERTENCIAS")
        for advertencia in advertencias:
            print("-", advertencia)

    print("\nProceso terminado. Los archivos originales no fueron modificados.")


if __name__ == "__main__":
    main()
