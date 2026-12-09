# Prueba 2. Evaluación de modelos de lenguaje mediante API

## 1. Descripción

Proyecto experimental que evalúa el desempeño de modelos de lenguaje (LLM) en tareas de segmentación silábica e identificación de las sílabas tónica y pretónica en palabras del español rioplatense.

La investigación se organiza en seis experimentos principales (corridas 03–08), precedidos por dos pruebas exploratorias. Se trabaja con una muestra de 200 palabras reales y un conjunto de 100 pseudopalabras verificadas como inexistentes, construidas a partir de patrones de contacto vocálico presentes en palabras reales.

Los objetivos son evaluar la capacidad de los modelos para aplicar criterios de silabeo, identificar correctamente el acento y reconocer la sílaba pretónica, así como analizar la influencia de las instrucciones, el formato de entrada y los ejemplos proporcionados en los prompts.

## 2. Modelos evaluados

- Gemma 4 26B (`gemma4-26b`).
- Qwen 3.8 (utilizado en las primeras pruebas exploratorias).
- Qwen 4 35B (`qwen4-35b`), utilizado desde la corrida 03.

La sustitución de Qwen 3.8 por Qwen 4-35B se debió a un error de disponibilidad de la API. Por lo tanto, los resultados de ambos modelos Qwen no deben interpretarse como una serie de mediciones realizadas con el mismo modelo.

## 3. Datos y referencias

### Corpus de palabras reales

Se utiliza una muestra de 200 palabras únicas y aisladas del español rioplatense.

Las respuestas se contrastan con tres referencias:

- **Oro:** segmentación y acentuación según el criterio ortográfico de la RAE.
- **Pylabeador:** implementación de Vera (2026), que coincide con el oro en las 200 palabras.
- **Silabeador:** implementación de Sanz-Lázaro (2026), que presenta discrepancias con el oro en 10 palabras.

Las 10 palabras conflictivas se identifican y analizan por separado.

### Corpus de pseudopalabras

Se incorporan 100 pseudopalabras verificadas como inexistentes, construidas para reproducir patrones de contacto vocálico de palabras reales. Su finalidad es explorar si el desempeño de los modelos depende, al menos parcialmente, de patrones posiblemente aprendidos durante el entrenamiento.

## 4. Experimentos y prompts

Los prompts se encuentran organizados por versión:

- [01. Prompts originales](prompts/01_originales)
- [02. Criterio RAE y corrección de la regla de la H](prompts/02_rae_h_corregida)
- [03. Salida JSON con identificación por ID](prompts/03_json_id)
- [04. JSON y restricción de no alterar la palabra](prompts/04_json_id_no_alterar)
- [05. Pseudopalabras](prompts/05_pseudopalabras)
- [06. Few-shot](prompts/06_fewshot)

### Resumen de los experimentos

| Experimento | Corrida | Objetivo |
|---|---|---|
| E1. Réplica por API | 03 | Evaluar la reproducción de los resultados obtenidos mediante la interfaz de chat. |
| E2. Criterio RAE explícito | 04 | Analizar el efecto de explicitar la convención ortográfica y corregir la regla de la H. |
| E3. Entrada JSON con ID | 05 | Evitar la pérdida de correspondencia entre estímulos y respuestas cuando los modelos alteran las palabras. |
| E4. Restricción de no alterar | 06 | Evaluar si una instrucción explícita evita la corrección o normalización de los estímulos. |
| E5. Pseudopalabras | 07 | Explorar la generalización de los modelos ante formas inexistentes. |
| E6. Few-shot | 08 | Evaluar el efecto de proporcionar uno o cinco ejemplos y combinar ejemplos con reglas explícitas. |

En el experimento few-shot se comparan cuatro condiciones:

- **V0:** sin ejemplos.
- **V1:** un ejemplo.
- **V5:** cinco ejemplos.
- **V5R:** cinco ejemplos más reglas explícitas.

Se realizan cinco repeticiones por condición, con aleatorización del orden de los ejemplos.

## 5. Métricas y análisis estadístico

Se utilizan las siguientes métricas:

- **Exactitud estricta:** proporción de respuestas que presentan simultáneamente silabeo, tónica y pretónica correctos.
- **Tónica por posición:** exactitud de la posición de la sílaba tónica, contada desde el final de la palabra.
- **Pretónica condicionada:** exactitud de la identificación de la pretónica en las respuestas en las que existe una pretónica en el oro y la posición de la tónica es correcta.

Para el análisis estadístico se utilizan:

- Intervalos de confianza del 95 % mediante bootstrap por palabra (2000 remuestreos).
- Prueba exacta de McNemar para comparaciones pareadas, sobre el voto mayoritario de las tres repeticiones.
- Corrección de Holm para comparaciones múltiples en el experimento few-shot.

Las comparaciones entre corridas se interpretan descriptivamente, ya que pueden intervenir cambios en los prompts, los modelos o las condiciones experimentales.

## 6. Estructura del proyecto

| Carpeta | Contenido |
|---|---|
| [data/raw/](data/raw) | Corpus originales de entrada. |
| [data/processed/](data/processed) | Corpus procesados, referencias y datos preparados para los análisis. |
| [outputs/api/](outputs/api) | Respuestas originales de las consultas a la API. |
| [outputs/chat/](outputs/chat) | Respuestas obtenidas mediante la interfaz de chat. |
| [prompts/](prompts) | Versiones de los prompts experimentales. |
| [reports/tables/](reports/tables) | Tablas de resultados. |
| [src/analysis/](src/analysis) | Scripts de comparación, evaluación y análisis estadístico. |
| [src/api/](src/api) | Scripts para consultar la API y recuperar respuestas. |
| [src/utils/](src/utils) | Herramientas auxiliares. |
| [scripts/diagnostico/](scripts/diagnostico) | Scripts de diagnóstico de conexión y modelos. |
| [archive/](archive) | Versiones anteriores de scripts y resultados. |

Los experimentos específicos cuentan también con sus propios directorios dentro de `src/analysis/experimentos/`.

## 7. Instalación y configuración

Se requiere Python 3.

Desde la raíz del proyecto, crear y activar un entorno virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install -r requirements.txt
```

Las credenciales de acceso a la API se configuran localmente mediante un archivo `.env`, con las variables correspondientes al servicio utilizado.

**Importante:** el archivo `.env` contiene credenciales privadas y no debe compartirse ni incluirse en el repositorio.

## 8. Ejecución de los análisis

Los comandos se ejecutan desde la raíz del proyecto.

Ejemplos para analizar la corrida 06:

```powershell
python .\src\analysis\comparar.py --corrida 06
python .\src\analysis\significancia.py --corrida 06
```

Los experimentos específicos disponen de scripts propios dentro de `src/analysis/experimentos/`.

Los resultados procesados se almacenan en `data/processed/` y las tablas y archivos de análisis se organizan en sus respectivas subcarpetas.

## 9. Trazabilidad y reproducibilidad

Se conservan las respuestas originales de la API en formato JSONL, junto con las versiones de los prompts, los datos de entrada, los resultados procesados y los archivos de análisis.

Las corridas se identifican mediante números y versiones de prompts para mantener la correspondencia entre las condiciones experimentales y sus resultados.

En particular, se procura conservar:

- Las respuestas originales de los modelos, sin modificaciones.
- Los parámetros de consulta, como temperatura y semillas.
- Los identificadores de los estímulos y las respuestas.
- Las versiones de los corpus y de las referencias.
- Los resultados de las comparaciones y los análisis estadísticos.
- Las versiones anteriores de los scripts y archivos relevantes.

Esta organización permite reconstruir las distintas etapas del experimento, revisar decisiones metodológicas y facilitar la reproducibilidad de los análisis.

## 10. Referencias

de Vera, J. (2026). *pylabeador* (Version 0.10.0) [Software]. PyPI. <https://pypi.org/project/pylabeador/>

Sanz-Lázaro, F. (2026). *silabeador* (Version 1.2.4.post1) [Software]. PyPI. <https://pypi.org/project/silabeador/>
