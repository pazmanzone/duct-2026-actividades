
from pathlib import Path

from openpyxl import load_workbook
import pylabeador
import silabeador


# Archivo que ya contiene las tres referencias de silabeo
entrada = Path("data/processed/corpus_tres_referencias.xlsx")
salida = entrada

wb = load_workbook(entrada)
ws = wb.active

encabezados = [celda.value for celda in ws[1]]
col_palabra = encabezados.index("Palabra") + 1

# Agregar columnas de tonicidad
col_pylabeador = ws.max_column + 1
col_silabeador = ws.max_column + 2

ws.cell(
    row=1,
    column=col_pylabeador,
    value="Tónica pylabeador (índice desde el inicio)"
)
ws.cell(
    row=1,
    column=col_silabeador,
    value="Tónica silabeador (índice desde el final)"
)

procesadas = 0

for fila in range(2, ws.max_row + 1):
    palabra = ws.cell(row=fila, column=col_palabra).value

    if not palabra or not isinstance(palabra, str):
        continue

    palabra = palabra.strip().lower()

    detalle = pylabeador.syllabify_with_details(palabra)
    tonica_pylabeador = detalle.stressed

    tonica_silabeador = silabeador.tonica(palabra)

    ws.cell(
        row=fila,
        column=col_pylabeador,
        value=tonica_pylabeador
    )
    ws.cell(
        row=fila,
        column=col_silabeador,
        value=tonica_silabeador
    )

    procesadas += 1

wb.save(salida)

print(f"Palabras procesadas: {procesadas}")
print(f"Archivo actualizado: {salida}")

