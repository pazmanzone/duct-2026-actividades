
#!/usr/bin/env python3
"""Pruebas estadísticas del experimento few-shot."""

from pathlib import Path
from itertools import combinations
import pandas as pd
from scipy.stats import friedmanchisquare, wilcoxon
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[4]
ARCHIVO = ROOT / "data" / "processed" / "fewshot" / "fewshot_detalle_errores.csv"
SALIDA = ROOT / "data" / "processed" / "fewshot"

CONDICIONES = ["V0", "V1", "V5", "V5R"]
METRICAS = {
    "exactitud_estricta": "estricta_ok",
    "silabeo": "silabeo_ok",
    "tonica": "tonica_ok",
    "pretonica": "pretonica_ok",
}


def holm(pvalores):
    return multipletests(pvalores, method="holm")[1]


def main():
    df = pd.read_csv(ARCHIVO, encoding="utf-8")
    df["repeticion"] = pd.to_numeric(df["repeticion"])
    for col in METRICAS.values():
        df[col] = pd.to_numeric(df[col])

    # Promedio de las cinco repeticiones para cada palabra y condición.
    datos = (
        df.groupby(["modelo", "id", "palabra", "condicion"], as_index=False)
        [list(METRICAS.values())].mean()
    )

    resultados_globales = []
    resultados_pares = []

    for modelo in sorted(datos["modelo"].unique()):
        dm = datos[datos["modelo"] == modelo]

        for nombre, columna in METRICAS.items():
            matriz = dm.pivot(index="id", columns="condicion", values=columna)
            matriz = matriz[CONDICIONES].dropna()

            if len(matriz) < 2:
                continue

            muestras = [matriz[c].values for c in CONDICIONES]
            stat, p = friedmanchisquare(*muestras)
            n = len(matriz)
            w = stat / (n * (len(CONDICIONES) - 1))

            resultados_globales.append({
                "modelo": modelo,
                "metrica": nombre,
                "n_palabras": n,
                "friedman_chi2": stat,
                "p": p,
                "kendall_W": w,
                **{f"media_{c}": matriz[c].mean() * 100 for c in CONDICIONES},
            })

            pares = list(combinations(CONDICIONES, 2))
            pvalores = []
            detalles = []

            for a, b in pares:
                x = matriz[a].values
                y = matriz[b].values
                stat_w, p_w = wilcoxon(
                    x, y, zero_method="wilcox",
                    alternative="two-sided"
                )
                pvalores.append(p_w)
                detalles.append({
                    "modelo": modelo,
                    "metrica": nombre,
                    "comparacion": f"{a} vs {b}",
                    "media_a_pct": x.mean() * 100,
                    "media_b_pct": y.mean() * 100,
                    "diferencia_pp": (y.mean() - x.mean()) * 100,
                    "wilcoxon_stat": stat_w,
                    "p_sin_ajustar": p_w,
                })

            ajustados = holm(pvalores)
            for fila, p_adj in zip(detalles, ajustados):
                fila["p_holm"] = p_adj
                fila["significativo_05"] = p_adj < 0.05
                resultados_pares.append(fila)

    pd.DataFrame(resultados_globales).to_csv(
        SALIDA / "fewshot_estadisticas_globales.csv",
        index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(resultados_pares).to_csv(
        SALIDA / "fewshot_estadisticas_pares.csv",
        index=False, encoding="utf-8-sig"
    )

    print("\nANÁLISIS GLOBAL: FRIEDMAN")
    print(pd.DataFrame(resultados_globales).round(4).to_string(index=False))

    print("\nCOMPARACIONES POR PARES: WILCOXON + HOLM")
    print(pd.DataFrame(resultados_pares).round(4).to_string(index=False))

    print("\nArchivos guardados en:", SALIDA)


if __name__ == "__main__":
    main()

