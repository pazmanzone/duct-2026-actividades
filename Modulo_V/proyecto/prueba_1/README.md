# Prueba 1. Evaluación de modelos de lenguaje para el silabeo y la identificación de la sílaba pretónica

## 1. Descripción

Experimento que evalúa dos modelos de lenguaje en tareas de silabeo, identificación de la sílaba tónica e identificación de la sílaba pretónica en palabras del español rioplatense.

**Modelos evaluados:**
- Gemma 4 26B (`gemma4-26b`)
- Qwen 3.8 (`qwen3.8`)

Las respuestas se obtuvieron mediante la interfaz de chat de CCAD.

## 2. Diseño experimental

Se compararon dos condiciones de prompting:

- **Mínima:** instrucciones breves.
- **Reglas:** instrucciones con reglas explícitas de silabeo.

El experimento comprende 200 palabras, 4 lotes, 2 modelos, 2 condiciones y 3 repeticiones por combinación.

## 3. Estructura del proyecto

- `data/raw/corpus_silabeo_204.xlsx`: corpus original.
- `data/processed/`: resultados de comparación y análisis en formato CSV.
- `outputs/chat/`: respuestas originales de los modelos.
- `prompts/`: instrucciones utilizadas en los experimentos.
- `archive/backup_antes_ajuste/`: copias de seguridad de resultados anteriores.
- `src/analysis/`: scripts de procesamiento y análisis.

## 4. Scripts de análisis

- [`src/analysis/comparar.py`](src/analysis/comparar.py): compara las respuestas de los modelos con el patrón de oro y el silabeador por reglas.
- [`src/analysis/errores.py`](src/analysis/errores.py): analiza y clasifica los errores.
- [`src/analysis/silabeador_compacto.py`](src/analysis/silabeador_compacto.py): implementa el silabeador por reglas utilizado como línea de base.

Para ejecutar los análisis, ir a la carpeta raíz `proyecto`:

```powershell
python .\prueba_1\src\analysis\comparar.py
```

## 5. Requisitos

Se requiere Python 3 y las bibliotecas utilizadas por los scripts de análisis, especificadas en [`requirements.txt`](requirements.txt).

Para instalar las dependencias desde la carpeta raíz `proyecto`:

```powershell
pip install -r .\prueba_1\requirements.txt
```

## 6. Alcance

Esta carpeta documenta la primera etapa experimental, realizada mediante la interfaz de chat de CCAD. La segunda etapa, basada en consultas mediante API, se encuentra documentada en [`../prueba_2/`](../prueba_2/).

Se conservan las respuestas originales y los resultados para permitir la trazabilidad del análisis.
python .\prueba_1\src\analysis\errores.py
