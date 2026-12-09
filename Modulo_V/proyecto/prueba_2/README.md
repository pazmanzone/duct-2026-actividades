# Prueba 2. Evaluación de modelos de lenguaje mediante API

## 1. Descripción

Proyecto experimental que evalúa el desempeño de modelos de lenguaje (LLM) en tareas de silabeo e identificación de las sílabas tónica y pretónica en palabras del español rioplatense.

Se trabaja con un corpus de 200 palabras reales y un conjunto de pseudopalabras.

## 2. Modelos evaluados

- Gemma 4 26B (`gemma4-26b`)
- Qwen 4 35B (`qwen4-35b`)

## 3. Experimentos y prompts

Los prompts se encuentran organizados por versión:

- [01. Prompts originales](prompts/01_originales/)
- [02. Corrección de la regla de la H](prompts/02_rae_h_corregida/)
- [03. Salida JSON con identificación por ID](prompts/03_json_id/)
- [04. JSON y restricción de no alterar la palabra](prompts/04_json_id_no_alterar/)
- [05. Pseudopalabras](prompts/05_pseudopalabras/)
- [06. Few-shot](prompts/06_fewshot/)

Las respuestas originales de las ocho corridas se conservan en [outputs/api/](outputs/api/):

- Corridas 01–06: pruebas iniciales y ajustes de prompts.
- [Corrida 07: pseudopalabras](outputs/api/corrida_07_pseudopalabras/).
- [Corrida 08: few-shot](outputs/api/corrida_08_fewshot/).

## 4. Estructura del proyecto

| Carpeta | Contenido |
|---|---|
| [data/raw/](data/raw/) | Corpus originales de entrada. |
| [data/processed/](data/processed/) | Corpus procesados, comparaciones y resultados estadísticos. |
| [outputs/api/](outputs/api/) | Respuestas originales de las consultas a la API. |
| [outputs/chat/](outputs/chat/) | Respuestas obtenidas mediante la interfaz de chat. |
| [prompts/](prompts/) | Versiones de los prompts experimentales. |
| [reports/tables/](reports/tables/) | Tablas de resultados. |
| [src/analysis/](src/analysis/) | Scripts de comparación, análisis y experimentos. |
| [src/api/](src/api/) | Scripts para consultar la API y recuperar respuestas. |
| [src/utils/](src/utils/) | Herramientas auxiliares. |
| [scripts/diagnostico/](scripts/diagnostico/) | Scripts de prueba de conexión y modelos. |
| [archive/](archive/) | Versiones anteriores de scripts y resultados. |

## 5. Instalación

Se requiere Python 3. Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Las credenciales de API se configuran localmente en `.env`. Este archivo no debe compartirse ni incluirse en Git.

## 6. Ejecución de análisis

Los comandos se ejecutan desde la raíz del proyecto. Ejemplos:

```powershell
python .\src\analysis\comparar.py --corrida 06
python .\src\analysis\errores.py --corrida 06
python .\src\analysis\significancia.py --corrida 06
```

Los resultados procesados se guardan en [data/processed/](data/processed/).

## 7. Trazabilidad

Se conservan los prompts, las respuestas originales, los resultados procesados y las versiones anteriores de los archivos para documentar las etapas experimentales y facilitar la reproducibilidad del proyecto.