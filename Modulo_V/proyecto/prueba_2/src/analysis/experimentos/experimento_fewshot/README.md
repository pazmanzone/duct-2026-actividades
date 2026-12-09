# Experimento few-shot — prueba_2

Experimento para comparar ejemplos resueltos con la condición base y con reglas declarativas.

## Archivos

- `data/prompts/ejemplos_fewshot.json`: cinco ejemplos externos a la muestra.
- `src/experiments/experimento_fewshot.py`: genera prompts y ejecuta las consultas a la API.
- `src/analysis/analizar_fewshot.py`: compara las respuestas con el patrón de oro y analiza errores.

## Ejemplos

| Fenómeno | Palabra | Salida |
|---|---|---|
| Diptongo creciente | hiena | hie-na |
| Diptongo decreciente | caudal | cau-dal |
| Hiato | caótico | ca-ó-ti-co |
| Hiato acentual | reúne | re-ú-ne |
| H intercalada | ahogar | a-ho-gar |

Convención de la h: se sigue la convención ortográfica de la RAE. La h intercalada no impide diptongos ni hiatos y se conserva en la sílaba correspondiente. El script comprueba automáticamente que ninguno de los cinco ejemplos aparezca en el corpus de evaluación.

## Diseño

- `V0`: sin ejemplos.
- `V1`: un ejemplo; el script rota los cinco ejemplos de forma equilibrada entre repeticiones.
- `V5`: cinco ejemplos, con el orden mezclado en cada repetición.
- `V5R`: cinco ejemplos más las reglas declarativas usadas en la primera ronda.

Por defecto se ejecutan cinco repeticiones, dos modelos (`gemma4-26b`, `qwen4-35b`) y cuatro condiciones: 40 consultas. La temperatura es 0 y se mantiene la configuración de razonamiento desactivado utilizada en las corridas anteriores.

## Instalación

Desde la raíz de `prueba_2`:

```powershell
pip install openai python-dotenv openpyxl
```

El proyecto debe tener en `.env`:

```text
CCAD_BASE_URL=...
CCAD_API_KEY=...
```

No agregues el `.env` al repositorio.

## Ejecución

Primero, generar y revisar los prompts sin llamar a la API:

```powershell
python .\src\experiments\experimento_fewshot.py --dry-run
```

Si el corpus no está en una de las rutas detectadas automáticamente:

```powershell
python .\src\experiments\experimento_fewshot.py --corpus .\data\processed\corpus_tres_referencias.xlsx --dry-run
```

Ejecutar el experimento:

```powershell
python .\src\experiments\experimento_fewshot.py
```

Ejecutar menos repeticiones (por ejemplo, tres):

```powershell
python .\src\experiments\experimento_fewshot.py --repeticiones 3
```

Ejecutar solo una condición o un modelo:

```powershell
python .\src\experiments\experimento_fewshot.py --condiciones V0 V1 V5
python .\src\experiments\experimento_fewshot.py --modelos gemma4-26b
```

Analizar los JSONL generados:

```powershell
python .\src\analysis\analizar_fewshot.py
```

## Salidas

- Prompts individuales: `data/processed/fewshot/prompts/`.
- Respuestas crudas: `respuestas/api/fewshot_YYYYMMDD_HHMMSS.jsonl`.
- Errores por palabra: `data/processed/fewshot/fewshot_detalle_errores.csv`.
- Resumen por modelo, condición y repetición: `data/processed/fewshot/fewshot_resumen_condiciones.csv`.

El JSONL conserva el prompt, modelo, condición, repetición, semilla, orden de ejemplos, respuesta cruda, uso y estado. Cada consulta se guarda inmediatamente y nunca se sobrescriben corridas anteriores.

## Detección de transferencia de patrones

La columna `posible_copia_patron` es una alerta exploratoria, no una prueba causal. Se marca cuando una palabra de evaluación contiene el mismo par vocálico que un ejemplo, el modelo le asigna la misma relación de agrupamiento silábico que al ejemplo y esa decisión contradice el patrón de oro. La columna `ejemplo_patron` identifica el ejemplo que dispara la alerta. La heurística es deliberadamente conservadora y no detecta todas las formas posibles de imitación.

## Nota metodológica

V1 distribuye un ejemplo distinto en cada repetición. Por eso conviene mantener cinco repeticiones si se quiere que cada uno de los cinco ejemplos aparezca una vez en esa condición. Si se usan tres repeticiones, solo se probarán tres de los cinco ejemplos en V1.
