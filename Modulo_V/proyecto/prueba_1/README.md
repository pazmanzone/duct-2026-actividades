# Prueba 1. Evaluación de modelos de lenguaje para el silabeo y la identificación de la sílaba pretónica

## 1. Descripción

Este experimento evalúa el desempeño de dos modelos de lenguaje en tareas de silabeo, identificación de la sílaba tónica e identificación de la sílaba pretónica en palabras del español rioplatense.

Se trabajó con dos modelos:

- Gemma 4 26B (`gemma4-26b`)
- Qwen 3.8 (`qwen3.8`)

Las respuestas se obtuvieron mediante la interfaz de chat de CCAD.

## 2. Diseño experimental

Se compararon dos condiciones de prompting:

- **Mínima:** instrucciones breves para realizar las tareas solicitadas.
- **Reglas:** instrucciones que incorporan reglas explícitas de silabeo.

El experimento comprende:

- 200 palabras.
- 4 lotes de palabras.
- 2 condiciones de prompting.
- 2 modelos.
- 3 repeticiones por combinación de modelo y condición.
- 12 archivos de respuestas en total.

## 3. Estructura del proyecto

```text
prueba_1/
├── archive/
│   └── backup_antes_ajuste/
├── data/
│   ├── raw/
│   │   └── corpus_silabeo_204.xlsx
│   └── processed/
│       ├── comparacion_detalle.csv
│       ├── comparacion_detalle_nueva.csv
│       ├── errores_detalle.csv
│       └── errores_detalle_nueva.csv
├── outputs/
│   └── chat/
├── prompts/
├── src/
│   └── analysis/
│       ├── comparar.py
│       ├── errores.py
│       └── silabeador_compacto.py
└── requirements.txt
```

## 4. Datos y resultados

- `data/raw/`: corpus original utilizado como referencia.
- `data/processed/`: archivos CSV generados por los análisis.
- `outputs/chat/`: respuestas originales de los modelos.
- `prompts/`: instrucciones utilizadas en cada lote y condición.
- `archive/`: copias de seguridad de los archivos de resultados anteriores.

Los archivos terminados en `_nueva` corresponden a las salidas generadas después de reorganizar y adaptar las rutas de los scripts. Se conservan también los CSV anteriores como respaldo y referencia.

## 5. Scripts

Los scripts de análisis se encuentran en `src/analysis/`.

### `comparar.py`

Compara las respuestas de los modelos con el patrón de oro y con el silabeador por reglas. Genera un archivo de comparación detallado.

Ejecución desde la carpeta raíz `proyecto`:

```powershell
python .\prueba_1\src\analysis\comparar.py
```

Salida predeterminada:

`prueba_1/data/processed/comparacion_detalle_nueva.csv`

### `errores.py`

Analiza y clasifica los errores de silabeo, identificación de la sílaba tónica e identificación de la pretónica.

Ejecución desde la carpeta raíz `proyecto`:

```powershell
python .\prueba_1\src\analysis\errores.py
```

Salida predeterminada:

`prueba_1/data/processed/errores_detalle_nueva.csv`

### `silabeador_compacto.py`

Implementa el silabeador por reglas utilizado como línea de base.

## 6. Requisitos

Se requiere Python 3 y las bibliotecas utilizadas por los scripts de análisis. Consultar el archivo `requirements.txt` de esta carpeta (`prueba_1`).

Para instalar la dependencia:

```powershell
pip install -r .\prueba_1\requirements.txt
```

## 7. Alcance

Esta carpeta documenta la primera etapa experimental, realizada mediante la interfaz de chat de CCAD. Las pruebas posteriores mediante API se encuentran documentadas en `prueba_2`.

Los archivos originales de respuestas y los resultados se conservan para permitir la trazabilidad del análisis.