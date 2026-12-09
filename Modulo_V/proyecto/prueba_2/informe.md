# Evaluación de modelos de lenguaje en la segmentación silábica y la identificación de la sílaba tónica y pretónica en español rioplatense: informe de la segunda prueba

María Paz Manzone Rodriguez · Módulo V · Actividad obligatoria 3 · [Repositorio](https://github.com/pazmanzone/duct-2026-actividades/tree/main/Modulo_V/proyecto/prueba_2)

## 1. Modelos, datos y métricas

La segunda prueba se hizo por API (temperatura 0, semillas 1234–1236, respuestas crudas en JSONL) con Gemma 26b y Qwen. Qwen 3.8 respondió en la corrida 01 pero dio error 400 en la 02; desde la 03 se usó Qwen 4-35b, que no es el modelo de la primera prueba. Se conservó la muestra de 200 palabras únicas y aisladas, contrastada con tres referencias: el oro (norma RAE), idéntico a pylabeador (de Vera, 2026), y silabeador (Sanz-Lázaro, 2026), que discrepa en 10 palabras (las conflictivas). Se agregaron 100 pseudopalabras verificadas como inexistentes, con el contacto vocálico de palabras reales. Métricas: la *estricta* exige silabeo, tónica y pretónica correctos; la *tónica por posición* compara la posición de la sílaba tónica contada desde el final de la palabra, no su texto; la *pretónica condicionada* es la exactitud de la pretónica en las respuestas con pretónica en el oro y tónica por posición correcta. Los intervalos son bootstrap del 95 % por palabra (2000 remuestreos); las comparaciones, McNemar exacto sobre el voto mayoritario de las 3 repeticiones, sin corrección por comparaciones múltiples. Los scripts de Python se elaboraron con asistencia de Claude (Anthropic).

## 2. Experimentos

**E1 · Corrida 03: réplica por API.** *Hipótesis:* los prompts originales por API reproducen el chat. *Cambio:* temperatura 0 y razonamiento desactivado. *Resultado:* Gemma lo replicó (silabeo 96,8 y tónica 94,5 % frente a 97,0 y 94,3 %); Qwen no. Faltó una respuesta (jaula, Qwen con reglas).

**E2 · Corrida 04: criterio RAE explícito.** *Hipótesis:* declarar el criterio y corregir la regla de la h mejora el silabeo. *Cambio:* se agregó “Seguí la convención ortográfica de la RAE” al prompt mínimo y, en el de reglas, se corrigió la regla 5 (la h ya no es consonante) y se cambiaron ejemplos. *Resultado:* el silabeo casi no varió (Gemma mínima, 96,8 a 96,7 %) y la estricta de Gemma mínima bajó de 92,5 a 84,2 %, con caída de la tónica (94,5 a 90,5 %) y de la pretónica condicionada (100 a 94,9 %).

**E3 · Corrida 05: entrada JSON con id.** *Hipótesis:* las palabras “faltantes” de la primera prueba eran palabras alteradas por el modelo, y un id único permite distinguirlas de las omitidas. *Cambio:* cada palabra se envió con un id único. *Resultado:* sin omisiones y con 3 respuestas alteradas (mahomá, acuosos, acoso, Gemma con reglas); la estricta subió respecto de la 04 en las cuatro condiciones (Gemma 91,7 y 86,7 %; Qwen 56,7 y 52,5 %).

**E4 · Corrida 06: instrucción de no alterar.** *Hipótesis:* instruir explícitamente no corregir elimina las alteraciones. *Cambio:* se agregó la restricción de no corregir ni normalizar. *Resultado:* 0 alteraciones y 0 omisiones. Gemma superó a Qwen en estricta (87,8 y 88,0 frente a 43,8 y 46,2 %; p \< 0,0001), y la de Qwen mínima cayó respecto de la 05 (56,7 a 43,8 %). Las reglas mejoraron solo la tónica de Qwen (49,2 a 69,8 %; p \< 0,0001) y empeoraron la de Gemma (94,2 a 90,0 %; p = 0,022 sin corregir); la estricta no cambió (Gemma p = 1,000; Qwen p = 0,73). En la 05 las reglas habían bajado la tónica de Qwen (72,3 a 63,0 %).

**E5 · Corrida 07: pseudopalabras.** *Hipótesis:* si parte del acierto viene de silabeos vistos en el entrenamiento, caerá con formas inventadas. *Cambio:* 100 pseudopalabras con el contacto vocálico de palabras reales. *Resultado:* Gemma cayó (estricta 87,8 a 70,0 % con prompt mínimo y 88,0 a 76,3 % con reglas); Qwen no (43,8 a 54,7 y 46,2 a 71,0 %). En el silabeo solo cayó Gemma mínima (96,2 a 74,0 %; p \< 0,0001), con la caída concentrada en hiatos (100 a 33,3 %); en Gemma con reglas (95,3 a 86,7 %; p = 0,22) y en Qwen (90,2 a 89,7 y 92,3 a 88,3 %) no hubo diferencias significativas. La evidencia de memorización es parcial.

**E6 · Corrida 08: few-shot.** *Hipótesis:* los ejemplos mejoran el desempeño, y más ejemplos o reglas, aún más. *Cambio:* V0 sin ejemplos, V1 un ejemplo, V5 cinco y V5R cinco más reglas; ejemplos ajenos a la muestra, cuyo orden se aleatorizó entre repeticiones; 5 repeticiones (Tabla 3). *Resultado:* en Gemma ninguna diferencia fue significativa tras Holm. En Qwen, V1 (+4,7 puntos; p = 0,028) y V5 (+4,4; p = 0,007) mejoraron respecto de V0, V1 y V5 no difirieron entre sí y V5R empeoró (−7,0; p \< 0,001); sus repeticiones variaron de 25,0 a 64,5 %. Qwen separó eu en reuma y seudo como en el ejemplo reúne (4 respuestas marcadas como posible copia en V1 y 6 en V5R), sin demostrar causalidad. V0 no es comparable con la 06 (95,5 y 34,5 frente a 87,8 y 43,8 %) por las 200 palabras por consulta.

## 3. Resultados

### Tabla 1. Estricta, tónica por posición y pretónica condicionada (%), con IC 95 %

| **Sistema y condición**                        | **Estricta**       | **Tónica por posición** | **Pretónica condicionada** |
|------------------------------------------------|--------------------|-------------------------|----------------------------|
| **Palabras reales (corrida 06, 200 palabras)** |                    |                         |                            |
| Gemma, mínima                                  | 87,8 \[83,3–92,3\] | 95,7 \[92,7–98,2\]      | 95,2 \[91,9–97,8\]         |
| Gemma, reglas                                  | 88,0 \[83,5–92,3\] | 91,5 \[87,5–95,2\]      | 100,0 \[100,0–100,0\]      |
| Qwen, mínima                                   | 43,8 \[37,8–50,2\] | 51,5 \[45,2–58,0\]      | 96,3 \[93,2–98,5\]         |
| Qwen, reglas                                   | 46,2 \[40,7–52,2\] | 72,8 \[68,3–77,2\]      | 65,9 \[59,6–72,2\]         |
| **Pseudopalabras (corrida 07, 100 palabras)**  |                    |                         |                            |
| Gemma, mínima                                  | 70,0 \[60,7–78,3\] | 93,7 (s/IC)             | 100,0 (s/IC)               |
| Gemma, reglas                                  | 76,3 \[68,0–84,3\] | 89,3 (s/IC)             | 99,1 (s/IC)                |
| Qwen, mínima                                   | 54,7 \[46,7–62,7\] | 89,7 (s/IC)             | 67,5 (s/IC)                |
| Qwen, reglas                                   | 71,0 \[64,0–77,7\] | 82,3 (s/IC)             | 97,3 (s/IC)                |

Pretónica condicionada: n = 186, 178, 108 y 177 palabras evaluables de 200 en palabras reales (IC por palabra); en pseudopalabras, 210, 231, 243 y 219 respuestas de 300. s/IC: intervalo no calculado.

### Tabla 2. Coincidencia (%) de cada modelo con cada referencia (corrida 06)

| **Sistema y condición** | **Silabeo: oro** | **Silabeo: pylab.** | **Silabeo: silab.** | **Tónica: oro** | **Tónica: pylab.** | **Tónica: silab.** |
|---|---|---|---|---|---|---|
| Gemma, mínima           | 96,2        | 96,2       | 91,2       | 94,2       | 94,2       | 89,7       |
| Gemma, reglas           | 95,3        | 95,3       | 90,3       | 90,0       | 90,0       | 85,5       |
| Qwen, mínima            | 90,2        | 90,2       | 88,7       | 49,2       | 49,2       | 48,2       |
| Qwen, reglas            | 92,3        | 92,3       | 89,5       | 69,8       | 69,8       | 68,3       |

Oro y pylabeador coinciden en las 200 palabras, por eso sus columnas son idénticas. Silab. = silabeador (Quilis).

### Tabla 3. Few-shot: exactitud estricta (%), media (desviación estándar) de 5 repeticiones

| **Modelo** | **V0**     | **V1**      | **V5**      | **V5R**    |
|------------|------------|-------------|-------------|------------|
| Gemma      | 95,5 (0,0) | 95,5 (0,8)  | 95,0 (0,5)  | 93,8 (1,1) |
| Qwen       | 34,5 (8,9) | 39,2 (14,8) | 38,9 (14,8) | 27,5 (4,0) |

## 4. Interpretación

Un buen silabeo no garantiza acertar la tónica: Qwen silabea con 90–92 %, pero su estricta no supera el 47 % (33,6 % en palabras graves y 90,6 % en agudas). Con la tónica por posición correcta, la pretónica casi siempre acierta en Gemma (95,2–100 %) y en Qwen mínima (96,3 %), pero cae a 65,9 % en Qwen con reglas por errores de silabeo (ai-sla-do, maes-tro). Ambos modelos coinciden más con la RAE que con Quilis (Gemma mínima: 96,2 frente a 91,2 %), pero se apartan de ella en la h intercalada: pro-hi-bir y a-hi-ja-do salieron así en 10 de 12 respuestas y re-hu-sar en 12 de 12. Sin las 10 palabras conflictivas los resultados casi no cambian (estricta de Gemma 87,2 y 87,4 %; de Qwen 44,2 y 46,7 %).

## 5. Limitaciones y ajustes antes de otra prueba

La muestra no cubre todos los fenómenos del español y, con palabras aisladas, no permite atribuir errores a sesgo dialectal. Las comparaciones entre corridas son descriptivas. La tónica por posición se cuenta desde el final: un error de silabeo antes de ella no la penaliza, pero fusionar o separar sílabas después la desplaza aun con acento correcto. Se propone ampliar y equilibrar la muestra, revisar las conflictivas, calcular los IC de las pseudopalabras y aumentar las repeticiones.

## Referencias bibliográficas

de Vera, J. (2026). *pylabeador* (Version 0.10.0) \[Software\]. PyPI. <https://pypi.org/project/pylabeador/>

Sanz-Lázaro, F. (2026). *silabeador* (Version 1.2.4.post1) \[Software\]. PyPI. <https://pypi.org/project/silabeador/>
