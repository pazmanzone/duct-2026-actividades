# Evaluación de modelos de lenguaje en la segmentación silábica y la identificación de la sílaba pretónica en español rioplatense: informe de la primera prueba

María Paz Manzone Rodriguez · Módulo V · Actividad obligatoria 2

## 1. Modelos y herramientas

La primera prueba se realizó el 28/11/26 con los modelos vllm/gemma4-26b y vllm/qwen3.8, en el chat de la plataforma del Centro de Cómputo de la UNC. Se mantuvo la configuración predeterminada, sin modificar la temperatura. En el caso de Qwen, el chat mostró razonamiento y llamadas a herramientas ajenas a la tarea. Para organizar y analizar los resultados se utilizaron Excel y Python 3.14 (Visual Studio Code, openpyxl), junto con tres scripts —un silabeador por reglas, un comparador y un clasificador de errores— elaborados con asistencia de Claude (Anthropic).

## 2. Datos (disponibles aquí)

Se trabajó con una muestra de 200 palabras únicas y aisladas. De ellas, 110 se seleccionaron de las listas de palabras del material de elicitación de SOCUS, corpus de habla del español de Córdoba cuyo reporte técnico incluye una serie diseñada específicamente para estudiar las transiciones vocálicas. Se incorporaron, además, 90 palabras para equilibrar las categorías lingüísticas de interés; se eliminaron cuatro entradas repetidas.

La clasificación se organizó según el tipo de contacto vocálico, ya que este condiciona la cantidad de sílabas y, por lo tanto, la identificación de la pretónica. La muestra incluyó diptongos crecientes (64; ej.: piano), decrecientes (42; aire) y homogéneos (15; ciudad); hiatos (43; aéreo), hiatos acentuales (15; país) y hiatos con h (18; ahora); y triptongos (3; buey). Las palabras con más de un contacto se asignaron a una sola categoría. Los grupos consonánticos, la tilde diacrítica, los prefijos y las palabras largas, previstos en la ficha, no se analizaron en esta prueba.

## 3. Procedimiento

Como patrón de oro se elaboró una anotación manual de silabeo, tónica y pretónica con criterio ortográfico de la RAE (considerando la h como consonante). La línea base estuvo constituida por un silabeador por reglas, desarrollado en Python.

Se diseñaron dos prompts: uno con una instrucción mínima y otro que explicitaba 12 reglas (8 de silabación y 4 de acentuación). Ambos solicitaban una respuesta en formato JSON con cuatro campos: palabra, silabeo, tónica y pretónica. Las palabras se mezclaron con una semilla fija y se distribuyeron en cuatro lotes de 50. Cada lote se envió en un chat nuevo, con tres ejecuciones por modelo y condición, lo que dio un total de 2400 respuestas.

**Comparación automática.** El envío de los prompts y la recuperación de las respuestas se hizo manualmente; el análisis posterior fue automatizado. Un script leyó los archivos de respuestas, extrajo las líneas JSON, normalizó minúsculas, espacios, guiones, y comparó el silabeo, la tónica y la pretónica con el patrón de oro. También calculó el F1 de fronteras silábicas, la estabilidad entre las 3 ejecuciones y los resultados por categoría. Un segundo script rotuló cada error mediante reglas explícitas. Las respuestas sin JSON legible se contabilizaron como errores.

**Decisiones.** Durante el procedimiento se tomaron algunas decisiones: se trabajó con 200 palabras únicas en lugar de las 204 entradas iniciales y se adoptó el criterio ortográfico y no el fonético para anotarlas de forma replicable. Para analizarlas con los LLMs, se utilizaron lotes de 50, ya que enviar una palabra por consulta resultaba inviable manualmente. Además, se detectó un error en el patrón de oro en la palabra “prohibir”, se corrigió tras la primera comparación (la pretónica es hi y no pro). Por último, el parseo toleró el texto adicional en las respuestas, para evaluar el silabeo y no el cumplimiento del formato.

## 4. Resultados

### Tabla 1. Exactitud (%) promedio de 3 repeticiones sobre 200 palabras y estabilidad (%)

| Sistema y condición | Silabeo | Tónica | Pretónica | Estabilidad |
|---|---|---|---|---|
| Silabeador por reglas | 100,0 | 100,0 | 100,0 | — |
| Gemma 26b, mínima | 97,0 | 94,3 | 93,2 | 95,5 |
| Gemma 26b, reglas | 97,7 | 89,8 | 89,8 | 91,5 |
| Qwen 3.8, mínima | 77,2 | 66,2 | 74,8 | 46,5 |
| Qwen 3.8, reglas | 79,8 | 63,3 | 68,3 | 34,0 |

El F1 de fronteras fue 98,6–98,7 en Gemma y 91,2–92,7 en Qwen. Los errores de Qwen se concentraron en el contacto vocálico: separó diptongos como hiato en 8–9 % de las respuestas y fusionó hiatos en 4–6%. Su identificación de la pretónica cayó en los hiatos con h (54–69%). En Gemma, la condición con reglas también redujo la exactitud de la pretónica en los hiatos (76,7%). Las palabras más difíciles fueron “aislado” (12 de 12 respuestas erróneas, ai-sla-do), cohete (10 de 12), duodeno y oblicuo (9 de 12).

## 5. Interpretación

**Pretónica.** El análisis de la pretónica mostró que, cuando el silabeo y la identificación de la tónica eran correctos, los modelos casi siempre identificaban correctamente la sílaba anterior: el error fue de 0,4% o menos en Gemma y de 0,2–3,0% en Qwen. Por lo tanto, la mayoría de los errores en la pretónica se originaron en etapas previas: la segmentación silábica y la localización del acento (6–10% en Gemma y 22–31% en Qwen).

**Reglas explícitas.** La inclusión de reglas explícitas mejoró ligeramente el silabeo (+0,7 puntos en Gemma y +2,6 en Qwen), pero empeoró la identificación de la tónica y la pretónica, así como la estabilidad de las respuestas en ambos modelos. En Qwen, por ejemplo, los errores de palabras graves clasificadas como agudas pasaron del 1,5 al 10,2%. En su razonamiento visible, el modelo llegó a tratar la -o final como consonante, en contradicción con una de las reglas proporcionadas.

**Alucinaciones.** Qwen alteró letras o tildes en 3–4% de las respuestas (Gemma ninguna) y en 1–3% indicó una tónica que no coincidía con las sílabas de su propio silabeo; en su razonamiento apareció “triun-flo” con tónica “fho” y una tilde inexistente en “heroico”.

**Formato.** Qwen no cumplió con “solo JSON”: razonó antes de responder y llamó a herramientas ajenas (fecha y lista de tareas). La primera recolección de Qwen quedó incompleta (50–75% de las palabras sin JSON legible): se detectó que varios archivos de texto no habían guardado correctamente las respuestas. Por este motivo, fue necesario volver a copiar las respuestas de los lotes 2 a 4 de la condición mínima y de los lotes 1 a 4 de la condición con reglas. No se repitieron las ejecuciones del modelo, sino que se recuperaron las respuestas originales. Aun así, en 5 de los 12 archivos finales faltó una palabra.

**Sesgos y estabilidad.** No hay evidencia suficiente para afirmar que los errores respondieran a un sesgo dialectal, dado que se trabajó con palabras aisladas, sin pronunciación. Sí se observó una tendencia a separar vocales (duodeno, individuo y diurético), silabeo posible en el habla real pero distinto del criterio ortográfico del patrón de oro; conviene rotular esos casos como conflictivos. Gemma fue estable (91,5–95,5 %) y Qwen no (34,0–46,5 %), por lo que una sola corrida de Qwen no sería confiable.

## 6. Limitaciones antes de otra prueba

Esta primera evaluación tiene carácter exploratorio. (1) La muestra es pequeña y desbalanceada (3 triptongos, 15 hiatos acentuales): es una prueba de concepto y no permite generalizar. (2) El patrón de oro fue elaborado por una sola anotadora y se detectó un error (la pretónica de prohibir) durante la comparación con el silabeador. (3) El silabeador se ajustó sobre este mismo corpus, por lo que su 100% no es independiente. (4) En el chat no se controlaron la temperatura, las herramientas ni el razonamiento; los lotes de 50 pudieron generar interferencia. (5) Tónica y pretónica se compararon como texto de la sílaba, y un silabeo distinto penalizó la tónica aunque el acento estuviera bien ubicado (“doble error”: 17–19% en Qwen); la clasificación de errores fue heurística. (6) Se mantuvieron formas de vosotros (habéis, estudiéis), ajenas al español rioplatense. (7) Los modelos difieren en más que el tamaño. Para la semana 3 se proponen una métrica de tónica por posición, marcar casos conflictivos, lotes más chicos y una muestra independiente para el silabeador.
