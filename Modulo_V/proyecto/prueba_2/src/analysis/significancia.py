
#!/usr/bin/env python3
"""
Análisis de significancia estadística para las corridas 03-06.

1. Intervalos de confianza del 95 % por bootstrap:
   - Unidad de remuestreo: palabra.
   - Medida por palabra: promedio de las respuestas disponibles.
   - 2000 remuestreos por defecto.

2. Prueba exacta de McNemar:
   - Unidad de análisis: palabra.
   - Voto mayoritario de las tres respuestas.
   - Comparaciones:
       a) mínima vs. reglas dentro de cada modelo;
       b) Gemma vs. Qwen dentro de cada condición.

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
CARPETA_DATOS = RAIZ / "data" / "processed"

METRICAS = [
    ("silabeo_ok", "Silabeo"),
    ("tonica_ok", "Tónica"),
    ("pretonica_ok", "Pretón."),
    ("estricta_ok", "Estricta"),
    ("tonica_pos_ok", "Tón.pos."),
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
    archivos = sorted(CARPETA_DATOS.glob(patron))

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
    superior = medias[int(0.975 * n_boot) - 1]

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

            for fila in filas:
                respondida = fila["respondida"]

                if respondida not in ("0", "1"):
                    raise ValueError(
                        f"Valor inválido de respondida: "
                        f"{modelo}/{condicion}/{palabra}"
                    )

                for campo, _ in METRICAS:
                    valor = fila[campo]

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


def analizar(datos, boot, semilla):
    """Calcula bootstrap y comparaciones de McNemar."""
    salida = []

    def imprimir(texto=""):
        print(texto)
        salida.append(texto)

    rng = random.Random(semilla)

    sistemas = sorted(
        clave for clave in datos
        if clave[0] != BASE
    )

    # ------------------------------------------------------ Bootstrap

    imprimir(
        f"\nExactitud (%) con IC del 95 % por bootstrap "
        f"({boot} remuestreos de palabras)\n"
    )

    imprimir(
        f"{'Modelo':<16}{'Cond.':<10}"
        + "".join(f"{nombre:>22}" for _, nombre in METRICAS)
    )

    for modelo, condicion in sistemas:
        palabras = datos[(modelo, condicion)]
        celdas = []

        for campo, _ in METRICAS:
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

            if not valores:
                celdas.append("Sin datos")
                continue

            media = 100 * sum(valores) / len(valores)
            inferior, superior = ic_bootstrap(
                valores, boot, rng
            )

            celdas.append(
                f"{media:.1f} [{100 * inferior:.1f}-{100 * superior:.1f}]"
            )

        imprimir(
            f"{modelo:<16}{condicion:<10}"
            + "".join(f"{celda:>22}" for celda in celdas)
        )

    # ------------------------------------------------------ McNemar

    pares = []
    modelos = sorted({modelo for modelo, _ in sistemas})

    # Mínima vs. reglas dentro de cada modelo
    for modelo in modelos:
        if (
            (modelo, "minima") in datos
            and (modelo, "reglas") in datos
        ):
            pares.append(
                ((modelo, "minima"), (modelo, "reglas"))
            )

    # Gemma vs. Qwen dentro de cada condición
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

    imprimir(
        "\nPrueba de McNemar exacta sobre estricta_ok "
        "(voto mayoritario por palabra)\n"
    )

    imprimir(
        f"{'A':<32}{'B':<32}"
        f"{'Solo A':>10}{'Solo B':>10}"
        f"{'Ambas':>9}{'Ninguna':>10}{'N':>7}{'p':>10}"
    )

    for A, B in pares:
        comunes = sorted(
            palabra
            for palabra in set(datos[A]) & set(datos[B])
            if all(
                fila["respondida"] == "1"
                for fila in datos[A][palabra] + datos[B][palabra]
            )
        )

        va = [
            voto(datos[A][palabra], "estricta_ok")
            for palabra in comunes
        ]

        vb = [
            voto(datos[B][palabra], "estricta_ok")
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
            f"{A[0] + '/' + A[1]:<32}"
            f"{B[0] + '/' + B[1]:<32}"
            f"{solo_a:>10}{solo_b:>10}"
            f"{ambas:>9}{ninguna:>10}"
            f"{len(comunes):>7}{p:>10.4f}"
        )

    imprimir(
        "\nNota: se realizan varias comparaciones sobre las mismas palabras. "
        "No se aplica corrección por comparaciones múltiples."
    )

    imprimir(
        "Las respuestas faltantes se excluyen de los cálculos. "
        "En McNemar se utilizan solamente palabras con las tres "
        "respuestas disponibles en ambos grupos."
    )

    imprimir(
        "Los intervalos bootstrap y McNemar se calculan por separado "
        "para cada corrida y versión de prompts."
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
        CARPETA_DATOS
        / f"significancia_corrida_{args.corrida}_{marca_tiempo}.txt"
    )

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(informe + "\n", encoding="utf-8")

    print(f"\nInforme guardado en: {destino}")


if __name__ == "__main__":
    main()
