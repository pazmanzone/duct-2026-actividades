
from pathlib import Path

from openpyxl import load_workbook
import pylabeador
import silabeador


# Rutas
entrada = Path("data/raw/prueba_2/corpus_silabeo_204_prueba2_rae_h.xlsx")
salida = Path("data/processed/corpus_tres_referencias.xlsx")

# Abrir el corpus
wb = load_workbook(entrada)
ws = wb.active

# Identificar la columna Palabra
encabezados = [celda.value for celda in ws[1]]
col_palabra = encabezados.index("Palabra") + 1

# Agregar las columnas de referencia
col_rae = ws.max_column + 1
col_quilis = ws.max_column + 2

ws.cell(row=1, column=col_rae, value="Referencia pylabeador (RAE)")
ws.cell(row=1, column=col_quilis, value="Referencia silabeador (Quilis)")

# Procesar cada palabra
procesadas = 0

for fila in range(2, ws.max_row + 1):
    palabra = ws.cell(row=fila, column=col_palabra).value

    if not palabra or not isinstance(palabra, str):
        continue

    palabra = palabra.strip().lower()

    ref_rae = "-".join(pylabeador.syllabify(palabra)).lower()
    ref_quilis = "-".join(silabeador.syllabify(palabra)).lower()

    ws.cell(row=fila, column=col_rae, value=ref_rae)
    ws.cell(row=fila, column=col_quilis, value=ref_quilis)

    procesadas += 1

# Guardar una copia, sin alterar el original
salida.parent.mkdir(parents=True, exist_ok=True)
wb.save(salida)

print(f"Palabras procesadas: {procesadas}")
print(f"Archivo generado: {salida}")
