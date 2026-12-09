"""Completa en corpus_pseudopalabras.xlsx la frecuencia (wordfreq) y la referencia de pylabeador.

Uso (desde la raíz del proyecto, con el Excel cerrado):
    python src\\analysis\\verificar_pseudopalabras.py data\\processed\\corpus_pseudopalabras.xlsx
    python src\\analysis\\verificar_pseudopalabras.py <entrada.xlsx> <salida.xlsx>   # opcional

Por defecto sobrescribe el mismo archivo. Las fórmulas se recalculan al abrirlo en Excel.
"""
import sys
import openpyxl
from wordfreq import zipf_frequency
from pylabeador import syllabify

COL_PSEUDO, COL_ORO, COL_ZIPF, COL_PYL = 2, 3, 12, 14   # B, C, L, N de la hoja Pseudopalabras


def silabeo_pylabeador(palabra):
    res = syllabify(palabra)
    sil = getattr(res, "syllables", res)
    return "-".join(sil)


def main(entrada, salida=None):
    salida = salida or entrada
    wb = openpyxl.load_workbook(entrada)
    ws = wb["Pseudopalabras"]
    descartar, discrepan = [], []
    for r in range(2, ws.max_row + 1):
        p = ws.cell(r, COL_PSEUDO).value
        if not p:
            continue
        z = zipf_frequency(p, "es")
        ws.cell(r, COL_ZIPF, z)
        if z > 0:
            descartar.append((p, z))
        try:
            s = silabeo_pylabeador(p)
        except Exception as e:
            s = f"ERROR: {e}"
        ws.cell(r, COL_PYL, s)
        oro = ws.cell(r, COL_ORO).value
        if s != oro:
            discrepan.append((p, oro, s))
    try:
        wb.save(salida)
    except PermissionError:
        sys.exit(f"No se pudo guardar {salida}: cerralo en Excel (o esperá a que OneDrive termine de sincronizar) y volvé a correr.")
    print(f"Guardado: {salida}")
    print(f"\nCon frecuencia > 0 (descartar o revisar en el DLE): {len(descartar)}")
    for p, z in descartar:
        print(f"  {p}: zipf={z}")
    print(f"\nOro distinto de pylabeador: {len(discrepan)}")
    for p, oro, s in discrepan:
        print(f"  {p}: oro={oro}  pylabeador={s}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Uso: python verificar_pseudopalabras.py <entrada.xlsx> [salida.xlsx]")
    main(*sys.argv[1:3])