# Proyecto de análisis de respuestas de modelos de lenguaje

## 1. Descripción

Proyecto desarrollado en el marco de la Diplomatura en Inteligencia Artificial.

El objetivo es analizar los errores de modelos de lenguaje (LLM) en dos tareas de procesamiento fonológico del español rioplatense:

- Silabeo de palabras.
- Identificación de la sílaba pretónica.

Se trabaja con un corpus de 204 registros, correspondientes a 200 palabras únicas, y se comparan las respuestas de los modelos con una referencia de anotación.

El proyecto contempla distintas versiones de prompts, condiciones de consulta y formatos de respuesta.

## 2. Modelos y condiciones

### Modelos

- Gemma 4 26B.
- Qwen 3.8 (corridas iniciales).
- Qwen 4 35B (corridas posteriores).

### Condiciones

- **Mínima:** instrucciones básicas para realizar la tarea.
- **Reglas:** instrucciones que incorporan criterios explícitos para realizar el análisis.

## 3. Versiones de prompts

Los prompts se encuentran organizados en cuatro directorios:

| Directorio | Descripción |
|---|---|
| `01_originales` | Prompts originales |
| `02_rae_h_corregida` | Prompts con corrección de criterios relacionados con la H |
| `03_json_id` | Respuestas en formato JSON con identificadores |
| `04_json_id_no_alterar` | Formato JSON con identificadores y preservación de la palabra original |

## 4. Corridas experimentales

Las corridas se conservan en `outputs/api/`.

| Corrida | Descripción |
|---|---|
| 01 | Corrida inicial |
| 02 | Corrida con Qwen no disponible |
| 03 | Prompts originales |
| 04 | Prompts corregidos |
| 05 | JSON con identificadores |
| 06 | JSON con identificadores y sin alterar la palabra |

Las corridas 01 y 02 corresponden a etapas iniciales y técnicas del proyecto. Los análisis comparativos y estadísticos implementados actualmente se aplican a las corridas 03, 04, 05 y 06.

Los archivos JSONL originales y los archivos de recuperación se conservan para mantener la trazabilidad de las respuestas.

## 5. Estructura del proyecto

```text
prueba_2/
│
├── archive/
│   ├── legacy_root/
│   └── legacy_processed/
│
├── data/
│   ├── raw/
│   │   └── prueba_2/
│   │       └── corpus_silabeo_204_prueba2_rae_h.xlsx
│   │
│   └── processed/
│
├── outputs/
│   ├── api/
│   │   ├── corrida_01_inicial/
│   │   ├── corrida_02_qwen_no_disponible/
│   │   ├── corrida_03_prompts_originales/
│   │   ├── corrida_04_prompts_corregidos/
│   │   ├── corrida_05_json_id/
│   │   └── corrida_06_json_id_no_alterar/
│   │
│   └── chat/
│
├── prompts/
│   ├── 01_originales/
│   ├── 02_rae_h_corregida/
│   ├── 03_json_id/
│   └── 04_json_id_no_alterar/
│
├── reports/
│   ├── figures/
│   └── tables/
│
├── scripts/
│
├── src/
│   ├── analysis/
│   │   ├── comparar.py
│   │   ├── errores.py
│   │   ├── significancia.py
│   │   └── silabeador_compacto.py
│   │
│   ├── api/
│   │   ├── cliente_api.py
│   │   ├── enviar.py
│   │   ├── recuperar_tercera.py
│   │   ├── recuperar_cuarta.py
│   │   └── recuperar_quinta.py
│   │
│   └── utils/
│       └── jsonl_a_txt.py
│
├── .env
├── .gitignore
├── README.md
└── requirements.txt
```

## 6. Instalación y entorno

Se utiliza Python 3 y un entorno virtual para gestionar las dependencias.

Desde la raíz del proyecto:

```powershell
python -m venv .venv
```

Activar el entorno:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install -r requirements.txt
```

Las credenciales de acceso a la API se almacenan en `.env`, mediante las variables:

```text
CCAD_BASE_URL
CCAD_API_KEY
```

No compartir ni versionar el archivo `.env`.

## 7. Procesamiento y análisis

Todos los comandos siguientes se ejecutan desde la raíz del proyecto.

### 7.1. Comparación con el corpus

El script `comparar.py` procesa las respuestas de una corrida y las compara con el corpus de referencia.

El corpus se encuentra en:

```text
data/raw/prueba_2/corpus_silabeo_204_prueba2_rae_h.xlsx
```

Ejemplo:

```powershell
python .\src\analysis\comparar.py --corrida 06
```

Corridas disponibles: `03`, `04`, `05` y `06`.

El script genera archivos de comparación detallada en:

```text
data/processed/
```

### 7.2. Análisis de errores

El script `errores.py` analiza los tipos de error presentes en las respuestas.

Ejemplo:

```powershell
python .\src\analysis\errores.py --corrida 06
```

También permite indicar un archivo de comparación específico:

```powershell
python .\src\analysis\errores.py --corrida 06 --detalle "data/processed/archivo.csv"
```

### 7.3. Análisis de significancia

El script `significancia.py` implementa procedimientos de bootstrap y pruebas de McNemar.

Ejemplo:

```powershell
python .\src\analysis\significancia.py --corrida 06
```

Parámetros opcionales:

- `--boot`: cantidad de remuestreos bootstrap. Valor predeterminado: 2000.
- `--semilla`: semilla para reproducibilidad. Valor predeterminado: 1.
- `--detalle`: ruta a un CSV de comparación específico.

Ejemplo:

```powershell
python .\src\analysis\significancia.py --corrida 06 --boot 5000 --semilla 1234
```

Los informes se generan en `data/processed/`.

### 7.4. Silabeador de referencia

El módulo `silabeador_compacto.py` contiene funciones auxiliares para el procesamiento y la comparación de las respuestas con la referencia.

## 8. Scripts auxiliares

El directorio `scripts/` contiene herramientas para:

- Consultar los modelos disponibles en la API.
- Comprobar la conexión.
- Probar modelos individuales.
- Evaluar parámetros de consulta.

Algunos de estos scripts realizan consultas reales a la API y pueden generar consumo de recursos. No deben ejecutarse como parte de los análisis locales.

## 9. Conservación y trazabilidad de los datos

Se mantienen separadas las siguientes categorías:

- **Datos originales:** corpus de referencia y respuestas originales de los modelos.
- **Prompts:** instrucciones utilizadas en cada versión experimental.
- **Resultados procesados:** archivos CSV y TXT generados por los análisis, almacenados en `data/processed/`.
- **Código fuente:** scripts de procesamiento, consulta y análisis.
- **Archivo histórico:** versiones anteriores de scripts y resultados procesados conservados en `archive/legacy_root/` y `archive/legacy_processed/`, respectivamente.

Los archivos originales no deben sobrescribirse durante el procesamiento. Los resultados generados deben conservar su identificación de corrida y fecha de procesamiento.

## 10. Consideraciones

- Ejecutar los comandos desde la raíz del proyecto.
- Mantener las credenciales fuera del código fuente.
- No modificar las respuestas originales de los modelos.
- Diferenciar las corridas exploratorias iniciales de las corridas analizadas estadísticamente.
- Registrar cualquier modificación de prompts, criterios de anotación o procedimientos de análisis.