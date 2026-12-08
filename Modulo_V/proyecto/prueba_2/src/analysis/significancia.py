
#!/usr/bin/env python3
"""
Análisis de significancia estadística para las corridas 03-06.

1. Intervalos de confianza del 95 % por bootstrap:
   - Unidad de remuestreo: palabra.
   - Medida por palabra: promedio de las respuestas disponibles.
   - 2000 remuestreos por defecto.
   - Análisis con todas las palabras y sin palabras conflictivas.

2. Prueba exacta de McNemar:
   - Unidad de análisis: palabra.
   - Voto mayoritario de las tres respuestas.
   - Comparaciones:
       a) mínima vs. reglas dentro de cada modelo;
       b) Gemma vs. Qwen dentro de cada condición.
   - Se analizan todas las métricas, con y sin palabras conflictivas.

Las respuestas faltantes no se consideran errores del modelo.
Los archivos originales y los CSV de comparación no se modifican.
"""

import argparse
import csv
import random
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from math import comb


RAIZ = Path(__file__).resolve().parents[2]
CARPETA_COMPARACIONES = RAIZ / "data" / "processed" / "comparaciones"
CARPETA_SIGNIFICANCIA = RAIZ / "data" / "processed" / "significancia"

METRICAS = [
    ("silabeo_ok", "Silabeo oro"),
    ("silabeo_pylabeador_ok", "Silabeo pylabeador"),
    ("silabeo_silabeador_ok", "Silabeo silabeador"),
    ("tonica_ok", "Tónica oro"),
    ("tonica_pylabeador_ok", "Tónica pylabeador"),
    ("tonica_silabeador_ok", "Tónica silabeador"),
    ("pretonica_ok", "Pretónica"),
    ("estricta_ok", "Estricta"),
    ("tonica_pos_ok", "Tón. pos."),
]

BASE = "silabeador-reglas"
MODELOS_ESPERADOS = {"gemma4-26b", "qwen4-35b"}


def localizar_detalle(corrida, ruta_manual=None):
    """Localiza el CSV de comparación correspondiente."""
    if ruta_manual:
        ruta = Path(ruta_manual)

        if not ruta.is_absolute():
            ruta = RAIZ / ruta

        if not ruta.exists():
            raise FileNotFoundError(f"No existe el archivo: {ruta}")

        return ruta

    patron = f"comparacion_detalle_corrida_{corrida}_*.csv"
    archivos = sorted(CARPETA_COMPARACIONES.glob(patron))

    if not archivos:
        raise FileNotFoundError(
            f"No se encontró ningún archivo con el patrón {patron}"
        )

    return archivos[-1]


def leer(ruta):
    """Agrupa las filas por (modelo, condición) y palabra."""
    datos = defaultdict(lambda: defaultdict(list))

    with open(ruta, encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            datos[(fila["sistema"], fila["condicion"])][
                fila["palabra"]
            ].append(fila)

    return datos


def es_conflictiva(filas):
    """Indica si una palabra está marcada como conflictiva."""
    return any(
        fila.get("conflictiva", "").strip() in ("1", "1.0")
        for fila in filas
    )


def mcnemar_exacto(b, c):
    """Calcula el p-valor bilateral exacto de McNemar."""
    n = b + c

    if n == 0:
        return 1.0

    k = min(b, c)

    return min(
        1.0,
        2 * sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    )


def voto(filas, campo):
    """
    Voto mayoritario de las respuestas disponibles.
    En caso de empate, se considera incorrecto.
    """
    aciertos = sum(float(fila[campo]) for fila in filas)
    return int(aciertos > len(filas) / 2)


def ic_bootstrap(valores, n_boot, rng):
    """Intervalo percentil del 95 % mediante bootstrap."""
    n = len(valores)

    if n == 0:
        return float("nan"), float("nan")

    medias = sorted(
        sum(valores[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(n_boot)
    )

    inferior = medias[int(0.025 * n_boot)]
    superior = medias[min(int(0.975 * n_boot), n_boot - 1)]

    return inferior, superior


def validar(datos):
    """Controla modelos, cantidad de respuestas y valores."""
    modelos = {modelo for modelo, _ in datos if modelo != BASE}

    if modelos != MODELOS_ESPERADOS:
        raise ValueError(
            "Los modelos encontrados no coinciden con los esperados.\n"
            f"Encontrados: {sorted(modelos)}\n"
            f"Esperados: {sorted(MODELOS_ESPERADOS)}"
        )

    print("\nCONTROL DE REPETICIONES")

    for clave, palabras in sorted(datos.items()):
        modelo, condicion = clave

        if modelo == BASE:
            continue

        distribucion = Counter(
            sum(fila["respondida"] == "1" for fila in filas)
            for filas in palabras.values()
        )

        print(
            f"{modelo} | {condicion}: "
            f"{len(palabras)} palabras | "
            f"respuestas válidas por palabra: "
            f"{dict(sorted(distribucion.items()))}"
        )

        for palabra, filas in palabras.items():
            if len(filas) != 3:
                raise ValueError(
                    f"Se esperaban 3 filas para "
                    f"{modelo}/{condicion}/{palabra}"
                )

            conflictos = {
                fila.get("conflictiva", "").strip()
                for fila in filas
            }

            if not conflictos.issubset({"0", "1", "0.0", "1.0"}):
                raise ValueError(
                    f"Valor inválido de conflictiva: "
                    f"{modelo}/{condicion}/{palabra}"
                )

            if len(conflictos) > 1:
                raise ValueError(
                    f"La marca de conflicto no coincide entre "
                    f"repeticiones: {modelo}/{condicion}/{palabra}"
                )

            for fila in filas:
                respondida = fila["respondida"]

                if respondida not in ("0", "1"):
                    raise ValueError(
                        f"Valor inválido de respondida: "
                        f"{modelo}/{condicion}/{palabra}"
                    )

                for campo, _ in METRICAS:
                    valor = fila.get(campo)

                    if valor is None:
                        raise ValueError(
                            f"Falta la columna {campo} en el CSV. "
                            "Generá nuevamente la comparación con "
                            "comparar.py actualizado."
                        )

                    if respondida == "1":
                        if valor not in ("0", "1", "0.0", "1.0"):
                            raise ValueError(
                                f"Valor inválido en {campo}: "
                                f"{modelo}/{condicion}/{palabra}: {valor!r}"
                            )

                    elif valor != "":
                        raise ValueError(
                            f"Fila no respondida con métrica no vacía: "
                            f"{modelo}/{condicion}/{palabra}"
                        )


def palabras_incluidas(palabras, sin_conflictos=False):
    """Devuelve las palabras incluidas en cada análisis."""
    if not sin_conflictos:
        return palabras

    return {
        palabra: filas
        for palabra, filas in palabras.items()
        if not es_conflictiva(filas)
    }


def calcular_valores(palabras, campo):
    """
    Calcula un promedio por palabra utilizando las respuestas disponibles.
    Cada palabra tiene el mismo peso, independientemente de las respuestas
    válidas que tenga.
    """
    valores = []

    for filas in palabras.values():
        respondidas = [
            fila for fila in filas
            if fila["respondida"] == "1"
        ]

        if not respondidas:
            continue

        promedio = (
            sum(float(fila[campo]) for fila in respondidas)
            / len(respondidas)
        )

        valores.append(promedio)

    return valores


def analizar_bootstrap(datos, boot, rng, imprimir):
    """Calcula exactitud e IC para todas las métricas."""
    sistemas = sorted(
        clave for clave in datos
        if clave[0] != BASE
    )

    for sin_conflictos in (False, True):
        if sin_conflictos:
            titulo = "SIN PALABRAS CONFLICTIVAS"
        else:
            titulo = "TODAS LAS PALABRAS"

        imprimir("\n" + "=" * 110)
        imprimir(f"BOOTSTRAP: {titulo}")
        imprimir("=" * 110)

        imprimir(
            f"{'Modelo':<16}{'Cond.':<10}"
            f"{'N palabras':>12}"
            + "".join(f"{nombre:>25}" for _, nombre in METRICAS)
        )

        for modelo, condicion in sistemas:
            palabras = palabras_incluidas(
                datos[(modelo, condicion)],
                sin_conflictos
            )

            celdas = []

            for campo, _ in METRICAS:
                valores = calcular_valores(palabras, campo)

                if not valores:
                    celdas.append("Sin datos")
                    continue

                media = 100 * sum(valores) / len(valores)

                inferior, superior = ic_bootstrap(
                    valores, boot, rng
                )

                celdas.append(
                    f"{media:.1f} "
                    f"[{100 * inferior:.1f}-{100 * superior:.1f}]"
                )

            imprimir(
                f"{modelo:<16}{condicion:<10}"
                f"{len(palabras):>12}"
                + "".join(f"{celda:>25}" for celda in celdas)
            )


def analizar_mcnemar(datos, imprimir):
    """Compara pares de sistemas mediante McNemar para cada métrica."""
    sistemas = sorted(
        clave for clave in datos
        if clave[0] != BASE
    )

    pares = []
    modelos = sorted({modelo for modelo, _ in sistemas})

    # Mínima vs. reglas dentro de cada modelo.
    for modelo in modelos:
        if (
            (modelo, "minima") in datos
            and (modelo, "reglas") in datos
        ):
            pares.append(
                ((modelo, "minima"), (modelo, "reglas"))
            )

    # Gemma vs. Qwen dentro de cada condición.
    for condicion in ("minima", "reglas"):
        for i, modelo_a in enumerate(modelos):
            for modelo_b in modelos[i + 1:]:
                if (
                    (modelo_a, condicion) in datos
                    and (modelo_b, condicion) in datos
                ):
                    pares.append(
                        ((modelo_a, condicion), (modelo_b, condicion))
                    )

    for sin_conflictos in (False, True):
        if sin_conflictos:
            titulo = "SIN PALABRAS CONFLICTIVAS"
        else:
            titulo = "TODAS LAS PALABRAS"

        imprimir("\n" + "=" * 110)
        imprimir(f"McNEMAR EXACTO: {titulo}")
        imprimir("=" * 110)

        imprimir(
            f"{'Métrica':<24}"
            f"{'A':<27}{'B':<27}"
            f"{'Solo A':>9}{'Solo B':>9}"
            f"{'Ambas':>9}{'Ninguna':>10}"
            f"{'N':>7}{'p':>10}"
        )

        for campo, nombre in METRICAS:
            for A, B in pares:
                comunes = []

                for palabra in sorted(
                    set(datos[A]) & set(datos[B])
                ):
                    filas_a = datos[A][palabra]
                    filas_b = datos[B][palabra]

                    if sin_conflictos and (
                        es_conflictiva(filas_a)
                        or es_conflictiva(filas_b)
                    ):
                        continue

                    # Para McNemar se requieren las tres respuestas
                    # disponibles en ambos grupos.
                    if not all(
                        fila["respondida"] == "1"
                        for fila in filas_a + filas_b
                    ):
                        continue

                    comunes.append(palabra)

                va = [
                    voto(datos[A][palabra], campo)
                    for palabra in comunes
                ]

                vb = [
                    voto(datos[B][palabra], campo)
                    for palabra in comunes
                ]

                solo_a = sum(
                    x and not y for x, y in zip(va, vb)
                )

                solo_b = sum(
                    y and not x for x, y in zip(va, vb)
                )

                ambas = sum(
                    x and y for x, y in zip(va, vb)
                )

                ninguna = sum(
                    not x and not y for x, y in zip(va, vb)
                )

                p = mcnemar_exacto(solo_a, solo_b)

                imprimir(
                    f"{nombre:<24}"
                    f"{A[0] + '/' + A[1]:<27}"
                    f"{B[0] + '/' + B[1]:<27}"
                    f"{solo_a:>9}{solo_b:>9}"
                    f"{ambas:>9}{ninguna:>10}"
                    f"{len(comunes):>7}{p:>10.4f}"
                )


def analizar(datos, boot, semilla):
    """Calcula bootstrap y comparaciones de McNemar."""
    salida = []

    def imprimir(texto=""):
        print(texto)
        salida.append(texto)

    rng = random.Random(semilla)

    cantidad_total = len(next(
        palabras
        for (modelo, _), palabras in datos.items()
        if modelo != BASE
    ))

    conflictivas = {
        palabra
        for (modelo, _), palabras in datos.items()
        if modelo != BASE
        for palabra, filas in palabras.items()
        if es_conflictiva(filas)
    }

    imprimir("ANÁLISIS DE SIGNIFICANCIA ESTADÍSTICA")
    imprimir(f"Palabras únicas en el análisis: {cantidad_total}")
    imprimir(f"Palabras conflictivas: {len(conflictivas)}")
    imprimir(
        f"Palabras sin conflictos: "
        f"{cantidad_total - len(conflictivas)}"
    )
    imprimir(f"Remuestreos bootstrap: {boot}")
    imprimir(f"Semilla: {semilla}")

    analizar_bootstrap(datos, boot, rng, imprimir)
    analizar_mcnemar(datos, imprimir)

    imprimir("\nNOTAS METODOLÓGICAS")
    imprimir(
        "En el bootstrap, la unidad de remuestreo es la palabra. "
        "Las respuestas disponibles se promedian por palabra."
    )
    imprimir(
        "En el análisis sin conflictos se excluyen las palabras "
        "marcadas como conflictivas en las tres referencias de silabeo."
    )
    imprimir(
        "En McNemar se utiliza el voto mayoritario de las tres "
        "respuestas y solamente se incluyen palabras con las tres "
        "respuestas disponibles en ambos grupos."
    )
    imprimir(
        "Las respuestas faltantes se excluyen de los cálculos."
    )
    imprimir(
        "Se realizan múltiples comparaciones sobre las mismas palabras. "
        "No se aplica corrección por comparaciones múltiples; "
        "los valores p deben interpretarse teniendo en cuenta esta limitación."
    )
    imprimir(
        "Los análisis se calculan por separado para cada corrida "
        "y versión de prompts."
    )

    return "\n".join(salida)


def main():
    parser = argparse.ArgumentParser(
        description="Bootstrap y McNemar para una corrida del proyecto."
    )

    parser.add_argument(
        "--corrida",
        required=True,
        choices=["03", "04", "05", "06"],
        help="Número de corrida."
    )

    parser.add_argument(
        "--detalle",
        default=None,
        help="Ruta opcional al CSV de comparación."
    )

    parser.add_argument(
        "--boot",
        type=int,
        default=2000,
        help="Cantidad de remuestreos bootstrap."
    )

    parser.add_argument(
        "--semilla",
        type=int,
        default=1,
        help="Semilla para reproducibilidad."
    )

    args = parser.parse_args()

    if args.boot < 1:
        parser.error("--boot debe ser mayor que cero.")

    ruta = localizar_detalle(
        args.corrida,
        args.detalle
    )

    print(f"Corrida: {args.corrida}")
    print(f"Archivo de comparación: {ruta}")

    datos = leer(ruta)
    validar(datos)

    informe = analizar(
        datos,
        args.boot,
        args.semilla
    )

    marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S")

    destino = (
        CARPETA_SIGNIFICANCIA
        / f"significancia_corrida_{args.corrida}_{marca_tiempo}.txt"
    )

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(informe + "\n", encoding="utf-8")

    print(f"\nInforme guardado en: {destino}")


if __name__ == "__main__":
    main()
