#!/usr/bin/env python3
"""
Utilidades compartidas por los scripts de la corrida 07 (pseudopalabras).

- Rutas del proyecto.
- Normalización de texto (igual que comparar.py, más NFC).
- Lectura de corpus_pseudopalabras.xlsx y corpus_tres_referencias.xlsx.

No modifica ningún archivo.
"""

import re
import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[4]

RUTA_PSEUDO = RAIZ / "data" / "processed" / "corpus_pseudopalabras.xlsx"
RUTA_REAL = RAIZ / "data" / "processed" / "corpus_tres_referencias.xlsx"

CARPETA_COMPARACIONES = RAIZ / "data" / "processed" / "pseudopalabras"
CARPETA_TABLAS = RAIZ / "reports" / "tables"

PROMPTS_PLANTILLA = RAIZ / "prompts" / "04_json_id_no_alterar"
PROMPTS_PSEUDO = RAIZ / "prompts" / "05_pseudopalabras"
CARPETA_CORRIDA_PSEUDO = RAIZ / "outputs" / "api" / "corrida_07_pseudopalabras"

BASE = "silabeador-reglas"
CONDICIONES = ["minima", "reglas"]

GUIONES = {"-", "–", "—"}


# ============================================================
# NORMALIZACIÓN
# ============================================================

def sin_acentos(texto):
    """Minúsculas, sin tildes y con espacios simples (para comparar encabezados)."""
    t = unicodedata.normalize("NFKD", str(texto))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.lower().split())


def normalizar(texto):
    """Minúsculas y espacios simples. Conserva las tildes."""
    if texto is None or pd.isna(texto):
        return ""
    texto = unicodedata.normalize("NFC", str(texto))
    return " ".join(texto.strip().lower().split())


def normalizar_campo(texto):
    """Como normalizar, pero unifica los guiones de 'sin pretónica' en '—'."""
    texto = normalizar(texto)
    return "—" if texto in GUIONES else texto


def limpiar_categoria(valor, exacta=False):
    """
    Categoría de contacto vocálico.
    Por defecto se quita lo que está entre paréntesis:
    'Hiato (a-é, e-o)' -> 'Hiato'.
    """
    if valor is None or pd.isna(valor) or not str(valor).strip():
        return "(sin categoría)"

    texto = " ".join(unicodedata.normalize("NFC", str(valor)).split())

    if not exacta:
        texto = re.sub(r"\s*\([^)]*\)", "", texto).strip()

    return texto or "(sin categoría)"


# ============================================================
# LECTURA DE CORPUS
# ============================================================

def columna(df, nombre):
    """Busca una columna por nombre, ignorando tildes y mayúsculas."""
    mapa = {sin_acentos(c): c for c in df.columns}
    clave = sin_acentos(nombre)

    if clave not in mapa:
        raise KeyError(
            f"No se encontró la columna {nombre!r}. "
            f"Columnas disponibles: {list(df.columns)}"
        )

    return mapa[clave]


def leer_real(ruta=RUTA_REAL):
    """
    Palabras reales del corpus (hoja Corpus), una vez por palabra
    (igual que comparar.py, que conserva la primera aparición).
    """
    df = pd.read_excel(ruta, sheet_name="Corpus")

    c_palabra = columna(df, "Palabra")
    c_silabeo = columna(df, "Silabeo")
    c_categoria = columna(df, "Tipo de transición vocálica")
    c_acento = columna(df, "Tipo de acentuación")

    real = {}

    for _, fila in df.iterrows():
        palabra = normalizar(fila[c_palabra])

        if not palabra or palabra in real:
            continue

        real[palabra] = {
            "palabra": palabra,
            "silabeo": normalizar_campo(fila[c_silabeo]),
            "categoria_cruda": fila[c_categoria],
            "acentuacion": normalizar(fila[c_acento]),
        }

    return real


def leer_pseudo(ruta=RUTA_PSEUDO):
    """
    Pseudopalabras (hoja Pseudopalabras) en el orden del Excel.
    Cada una recibe el identificador P001, P002, ... según su posición.
    """
    df = pd.read_excel(ruta, sheet_name="Pseudopalabras")

    c_pseudo = columna(df, "Pseudopalabra")
    c_silabeo = columna(df, "Silabeo (oro)")
    c_tonica = columna(df, "Sílaba tónica")
    c_pretonica = columna(df, "Sílaba pretónica")
    c_acento = columna(df, "Tipo de acentuación")
    c_categoria = columna(df, "Tipo de transición vocálica")
    c_base = columna(df, "Palabra real base")
    c_zipf = columna(df, "Frecuencia wordfreq (zipf, es)")
    c_dle = columna(df, "Revisar en DLE (manual)")
    c_pyl = columna(df, "Referencia pylabeador (RAE)")

    filas = []

    for _, fila in df.iterrows():
        palabra = normalizar(fila[c_pseudo])

        if not palabra:
            continue

        n = len(filas) + 1
        zipf = pd.to_numeric(fila[c_zipf], errors="coerce")
        dle = fila[c_dle]

        filas.append({
            "n": n,
            "id": f"P{n:03d}",
            "palabra": palabra,
            "silabeo": normalizar_campo(fila[c_silabeo]),
            "tonica": normalizar(fila[c_tonica]),
            "pretonica": normalizar_campo(fila[c_pretonica]),
            "acentuacion": normalizar(fila[c_acento]),
            "categoria_cruda": fila[c_categoria],
            "base": normalizar(fila[c_base]),
            "zipf": None if pd.isna(zipf) else float(zipf),
            "dle": "" if pd.isna(dle) else str(dle).strip(),
            "pylabeador": normalizar_campo(fila[c_pyl]),
        })

    return filas
