# Prueba 2. Evaluación de modelos de lenguaje mediante API

## 1. Descripción

Segunda etapa experimental del proyecto, orientada al análisis de errores de modelos de lenguaje (LLM) en tareas de silabeo e identificación de la sílaba pretónica en palabras del español rioplatense.

Se utiliza un corpus de 204 registros, correspondientes a 200 palabras únicas, y se comparan las respuestas de los modelos con una referencia de anotación.

## 2. Modelos y condiciones

**Modelos evaluados:**
- Gemma 4 26B (`gemma4-26b`)
- Qwen 3.8 (corridas iniciales)
- Qwen 4 35B (corridas posteriores)

**Condiciones de prompting:**
- **Mínima:** instrucciones básicas.
- **Reglas:** instrucciones con criterios explícitos de silabeo.

## 3. Prompts y corridas

Los prompts se organizan en cuatro versiones:

- [Prompts originales](prompts/01_originales/)
- [Prompts con corrección de la regla de la H](prompts/02_rae_h_corregida/)
- [Prompts con salida JSON e identificación por ID](prompts/03_json_id/)
- [Prompts con salida JSON y restricción de no alterar la palabra](prompts/04_json_id_no_alterar/)

Las respuestas originales se conservan en `outputs/api/`, organizadas en seis corridas:

- [Corrida 01: inicial](outputs/api/corrida_01_inicial/)
- [Corrida 02: Qwen no disponible](outputs/api/corrida_02_qwen_no_disponible/)
- [Corrida 03: prompts originales](outputs/api/corrida_03_prompts_originales/)
- [Corrida 04: prompts corregidos](outputs/api/corrida_04_prompts_corregidos/)
- [Corrida 05: JSON con ID](outputs/api/corrida_05_json_id/)
- [Corrida 06: JSON con ID y sin alterar la palabra](outputs/api/corrida_06_json_id_no_alterar/)

Los análisis comparativos y estadísticos actuales se aplican a las corridas 03, 04, 05 y 06.

## 4. Estructura del proyecto

- [`data/raw/`](data/raw/): corpus de referencia.
- [`data/processed/`](data/processed/): resultados de procesamiento y análisis en formato CSV.
- [`outputs/api/`](outputs/api/): respuestas originales obtenidas mediante API.
- [`outputs/chat/`](outputs/chat/): respuestas obtenidas mediante la interfaz de chat.
- [`prompts/`](prompts/): versiones de las instrucciones experimentales.
- [`reports/figures/`](reports/figures/): figuras generadas.
- [`reports/tables/`](reports/tables/): tablas de resultados.
- [`src/analysis/`](src/analysis/): scripts de comparación, análisis de errores y significancia estadística.
- [`src/api/`](src/api/): scripts de consulta y recuperación de respuestas.
- [`src/utils/`](src/utils/): herramientas auxiliares.
- [`archive/`](archive/): versiones anteriores de scripts y resultados.

## 5. Instalación

Se requiere Python 3. Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Las credenciales de acceso a la API deben configurarse localmente en un archivo `.env`. Este archivo no debe compartirse ni incluirse en Git.

## 6. Ejecución de los análisis

Todos los comandos se ejecutan desde la raíz del proyecto.

**Comparación con el corpus de referencia:**

```powershell
python .\src\analysis\comparar.py --corrida 06
```

**Análisis de errores:**

```powershell
python .\src\analysis\errores.py --corrida 06
```

Para generar o consultar un análisis detallado a partir de un archivo específico:

```powershell
python .\src\analysis\errores.py --corrida 06 --detalle "data/processed/archivo.csv"
```

**Análisis estadístico:**

```powershell
python .\src\analysis\significancia.py --corrida 06
```

El análisis estadístico incluye procedimientos de bootstrap y pruebas de McNemar. Los parámetros de remuestreo y la semilla pueden modificarse mediante `--boot` y `--semilla`.

Los resultados se guardan en [`data/processed/`](data/processed/).

## 7. Trazabilidad y reproducibilidad

Se conservan los prompts, las respuestas originales, los resultados procesados y las distintas versiones de los scripts para documentar las etapas experimentales y permitir la trazabilidad del análisis.

Las corridas exploratorias iniciales se distinguen de aquellas utilizadas en las comparaciones y evaluaciones estadísticas.
