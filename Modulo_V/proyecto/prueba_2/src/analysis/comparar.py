
#!/usr/bin/env python3
"""
Compara las respuestas de una corrida de modelos con el corpus de referencia.

- Lee los JSONL originales y sus archivos de recuperación.
- Procesa una versión de prompts por vez.
- Usa palabra para las corridas sin ID e ID para las corridas con ID.
- Conserva las respuestas originales de los modelos.
- No modifica archivos de entrada.
- Genera un CSV nuevo en data/processed/.
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

# Incorporar la raíz del proyecto a las rutas de búsqueda de Python.
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from src.analysis import silabeador_compacto as base


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

CARPETA_API = RAIZ / "outputs" / "api"
CARPETA_PROCESADOS = RAIZ / "data" / "processed" / "comparaciones_corregidas"

CORPUS_DEFAULT = RAIZ / "data" / "processed" / "corpus_tres_referencias.xlsx"

CORRIDAS = {
    "03": "corrida_03_prompts_originales",
    "04": "corrida_04_prompts_corregidos",
    "05": "corrida_05_json_id",
    "06": "corrida_06_json_id_no_alterar",
}

BASE = "silabeador-reglas"


# ============================================================
# NORMALIZACIÓN Y LECTURA DEL CORPUS
# ============================================================

def normalizar(texto):
    """Normaliza espacios y mayúsculas, pero conserva las tildes."""
    if texto is None or pd.isna(texto):
        return ""
    return " ".join(str(texto).strip().lower().split())


def normalizar_campo(texto):
    """Normaliza campos de respuesta para compararlos."""
    texto = normalizar(texto)
    if texto in {"-", "–", "—", ""}:
        return "—" if texto else ""
    return texto



def silaba_por_indice(silabeo, indice):
    """Obtiene la sílaba tónica a partir de un índice."""
    silabas = [
        s.strip().lower()
        for s in str(silabeo).split("-")
        if s.strip()
    ]

    if not silabas or pd.isna(indice):
        return ""

    try:
        return silabas[int(indice)]
    except (ValueError, IndexError, TypeError):
        return ""


def cargar_oro(ruta):
    """Carga el oro y las referencias de las dos bibliotecas."""
    df = pd.read_excel(ruta, sheet_name="Corpus")

    oro = {}

    for _, fila in df.iterrows():
        palabra = normalizar(fila["Palabra"])

        if not palabra or palabra == "nan" or palabra in oro:
            continue

        silabeo_oro = normalizar(fila["Silabeo"])
        silabeo_pylabeador = normalizar(
            fila["Referencia pylabeador (RAE)"]
        )
        silabeo_silabeador = normalizar(
            fila["Referencia silabeador (Quilis)"]
        )

        tonica_pylabeador = silaba_por_indice(
            silabeo_pylabeador,
            fila["Tónica pylabeador (índice desde el inicio)"]
        )

        tonica_silabeador = silaba_por_indice(
            silabeo_silabeador,
            fila["Tónica silabeador (índice desde el final)"]
        )

        referencias_silabeo = [
            silabeo_oro,
            silabeo_pylabeador,
            silabeo_silabeador,
        ]

        oro[palabra] = {
            "palabra": palabra,
            "silabeo": silabeo_oro,
            "tonica": normalizar(fila["Sílaba tónica"]),
            "pretonica": normalizar_campo(fila["Sílaba pretónica"]),
            "cat": normalizar(fila["Tipo de acentuación"]),

            "silabeo_pylabeador": silabeo_pylabeador,
            "silabeo_silabeador": silabeo_silabeador,

            "tonica_pylabeador": tonica_pylabeador,
            "tonica_silabeador": tonica_silabeador,

            "conflictiva": int(
                len(set(referencias_silabeo)) > 1
            ),
        }

    return oro



# ============================================================
# LECTURA DE PROMPTS: PALABRAS ESPERADAS E IDENTIFICADORES
# ============================================================


def extraer_entrada_json(prompt):
    """Extrae el objeto o la lista JSON de entrada de un prompt."""
    marcador = prompt.find("Entrada:")

    if marcador == -1:
        return None

    # Buscar el primer carácter no blanco después de "Entrada:".
    inicio = marcador + len("Entrada:")
    while inicio < len(prompt) and prompt[inicio].isspace():
        inicio += 1

    if inicio >= len(prompt):
        return None

    # La entrada puede comenzar con { o con [.
    if prompt[inicio] not in "{[":
        return None

    try:
        objeto, _ = json.JSONDecoder().raw_decode(prompt[inicio:])
        return objeto
    except json.JSONDecodeError:
        return None




def palabras_esperadas(prompt):
    """
    Devuelve una lista de elementos:
    [{"id": ..., "palabra": ...}, ...]

    Reconoce:
    - JSON con estructura {"palabras": [...]}
    - Lista JSON directa [...]
    - Prompts tradicionales con "Palabras:"
    """
    objeto = extraer_entrada_json(prompt)

    if isinstance(objeto, dict):
        elementos = objeto.get("palabras", [])
    elif isinstance(objeto, list):
        elementos = objeto
    else:
        elementos = None

    if elementos is not None:
        return [
            {
                "id": str(item.get("id", "")).strip(),
                "palabra": normalizar(item.get("palabra", "")),
            }
            for item in elementos
            if isinstance(item, dict)
        ]

    coincidencia = re.search(
        r"Palabras:\s*(.*)",
        prompt,
        flags=re.IGNORECASE | re.DOTALL
    )

    if not coincidencia:
        raise ValueError(
            "No se pudo encontrar la lista de palabras en el prompt."
        )

    texto = coincidencia.group(1).strip()

    palabras = [
        normalizar(p)
        for p in texto.split(",")
        if normalizar(p)
    ]

    return [
        {"id": "", "palabra": palabra}
        for palabra in palabras
    ]



# ============================================================
# LECTURA DE RESPUESTAS JSONL
# ============================================================

def cargar_registros(ruta):
    """Lee un archivo JSONL, una entrada por línea."""
    registros = []

    with ruta.open("r", encoding="utf-8-sig") as archivo:
        for numero, linea in enumerate(archivo, start=1):
            if not linea.strip():
                continue

            try:
                registros.append(json.loads(linea))
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"JSON inválido en {ruta}, línea {numero}: {error}"
                )

    return registros


def archivos_de_corrida(numero):
    """Localiza los JSONL originales y de recuperación de una corrida."""
    carpeta = CARPETA_API / CORRIDAS[numero]

    if not carpeta.exists():
        raise FileNotFoundError(
            f"No existe la carpeta de la corrida: {carpeta}"
        )

    archivos = sorted(carpeta.glob("*.jsonl"))

    if not archivos:
        raise FileNotFoundError(
            f"No se encontraron archivos JSONL en {carpeta}"
        )

    return archivos


def obtener_consultas(numero):
    """
    Combina archivos originales y recuperaciones.

    Solo incorpora consultas exitosas.
    Rechaza claves duplicadas entre consultas exitosas.
    """
    consultas = {}
    errores = []

    for archivo in archivos_de_corrida(numero):
        registros = cargar_registros(archivo)

        for registro in registros:
            if registro.get("estado") != "exito":
                errores.append({
                    "archivo": archivo.name,
                    "modelo": registro.get("nombre_modelo"),
                    "condicion": registro.get("condicion"),
                    "lote": registro.get("lote"),
                    "repeticion": registro.get("repeticion"),
                })
                continue

            clave = (
                registro.get("nombre_modelo"),
                registro.get("condicion"),
                registro.get("lote"),
                registro.get("repeticion"),
            )

            if clave in consultas:
                raise ValueError(
                    "Consulta exitosa duplicada: "
                    f"{clave}. Revisar los archivos de entrada."
                )

            consultas[clave] = registro

    return consultas, errores


def interpretar_respuesta(respuesta_raw):
    """
    Interpreta una respuesta que contiene un objeto JSON por línea.
    Devuelve los objetos válidos.
    """
    objetos = []
    lineas_invalidas = []

    for numero, linea in enumerate(
        str(respuesta_raw or "").splitlines(),
        start=1
    ):
        linea = linea.strip()

        if not linea:
            continue

        # Permite tolerar bloques Markdown si aparecieran.
        if linea.startswith("```"):
            continue

        try:
            objeto = json.loads(linea)
            if isinstance(objeto, dict):
                objetos.append(objeto)
            else:
                lineas_invalidas.append(numero)

        except json.JSONDecodeError:
            lineas_invalidas.append(numero)

    return objetos, lineas_invalidas


# ============================================================
# EVALUACIÓN DE RESPUESTAS
# ============================================================

def posicion_tonica(silabeo, tonica):
    silabas = [
        normalizar(s)
        for s in str(silabeo).split("-")
        if s.strip()
    ]

    tonica = normalizar(tonica)

    if not silabas or not tonica:
        return None

    try:
        posicion_desde_inicio = len(silabas) - 1 - silabas[::-1].index(tonica)
        return len(silabas) - 1 - posicion_desde_inicio
    except ValueError:
        return None




def evaluar_campos(oro, respuesta):
    """Compara la respuesta con el oro y las referencias."""

    if respuesta is None:
        return {
            "respondida": 0,
            "silabeo_ok": None,
            "tonica_ok": None,
            "pretonica_ok": None,
            "estricta_ok": None,
            "tonica_pos_ok": None,
            "pretonica_condicionada_ok": None,
            "pretonica_evaluable": 0,
            "silabeo_pylabeador_ok": None,
            "silabeo_silabeador_ok": None,
            "tonica_pylabeador_ok": None,
            "tonica_silabeador_ok": None,
            "conflictiva": oro["conflictiva"],
        }

    silabeo = normalizar(respuesta.get("silabeo", ""))
    tonica = normalizar(respuesta.get("tonica", ""))
    pretonica = normalizar_campo(
        respuesta.get("pretonica", "")
    )

    silabeo_ok = int(
        normalizar_campo(silabeo)
        == normalizar_campo(oro["silabeo"])
    )

    tonica_ok = int(
        normalizar_campo(tonica)
        == normalizar_campo(oro["tonica"])
    )

    pretonica_ok = int(
        normalizar_campo(pretonica)
        == normalizar_campo(oro["pretonica"])
    )

    posicion_modelo = posicion_tonica(silabeo, tonica)
    posicion_oro = posicion_tonica(
        oro["silabeo"],
        oro["tonica"]
    )

    tonica_pos_ok = (
        int(posicion_modelo == posicion_oro)
        if posicion_modelo is not None
        and posicion_oro is not None
        else 0
    )

    # La pretónica solo se evalúa si el modelo acertó
    # tanto el silabeo como la sílaba tónica.
    pretonica_evaluable = int(
        silabeo_ok == 1 and tonica_ok == 1
    )

    pretonica_condicionada_ok = (
        pretonica_ok
        if pretonica_evaluable
        else None
    )

    return {
        "respondida": 1,
        "silabeo_ok": silabeo_ok,
        "tonica_ok": tonica_ok,
        "pretonica_ok": pretonica_ok,
        "estricta_ok": int(
            silabeo_ok == 1
            and tonica_ok == 1
            and pretonica_ok == 1
        ),
        "tonica_pos_ok": tonica_pos_ok,
        "pretonica_condicionada_ok":
            pretonica_condicionada_ok,
        "pretonica_evaluable": pretonica_evaluable,
        "silabeo_pylabeador_ok": int(
            normalizar_campo(silabeo)
            == normalizar_campo(oro["silabeo_pylabeador"])
        ),
        "silabeo_silabeador_ok": int(
            normalizar_campo(silabeo)
            == normalizar_campo(oro["silabeo_silabeador"])
        ),
        "tonica_pylabeador_ok": int(
            normalizar_campo(tonica)
            == normalizar_campo(oro["tonica_pylabeador"])
        ),
        "tonica_silabeador_ok": int(
            normalizar_campo(tonica)
            == normalizar_campo(oro["tonica_silabeador"])
        ),
        "conflictiva": oro["conflictiva"],
    }




# ============================================================
# PROCESAMIENTO DE UNA CORRIDA
# ============================================================



def procesar_corrida(numero, oro):
    consultas, errores_api = obtener_consultas(numero)

    filas = []
    advertencias = []

    print(f"\nConsultas exitosas: {len(consultas)}")
    print(f"Consultas fallidas originales: {len(errores_api)}")

    for clave, registro in sorted(
        consultas.items(),
        key=lambda item: (
            item[0][0],
            item[0][1],
            item[0][2],
            item[0][3],
        )
    ):
        nombre_modelo, condicion, lote, repeticion = clave

        esperadas = palabras_esperadas(
            registro.get("prompt", "")
        )

        respuestas, lineas_invalidas = interpretar_respuesta(
            registro.get("respuesta_raw", "")
        )

        if lineas_invalidas:
            advertencias.append(
                f"{nombre_modelo}/{condicion}/lote{lote}/rep{repeticion}: "
                f"{len(lineas_invalidas)} líneas de respuesta inválidas."
            )

        tiene_ids = any(item["id"] for item in esperadas)

        if tiene_ids:
            mapa_respuestas = {}

            for respuesta in respuestas:
                identificador = str(
                    respuesta.get("id", "")
                ).strip()

                if not identificador:
                    advertencias.append(
                        f"Respuesta sin ID: {nombre_modelo}, "
                        f"{condicion}, lote {lote}, repetición {repeticion}."
                    )
                    continue

                if identificador in mapa_respuestas:
                    raise ValueError(
                        f"ID repetido {identificador} en "
                        f"{nombre_modelo}, {condicion}, "
                        f"lote {lote}, repetición {repeticion}."
                    )

                mapa_respuestas[identificador] = respuesta

        else:
            mapa_respuestas = {}

            for respuesta in respuestas:
                palabra_devuelta = normalizar(
                    respuesta.get("palabra", "")
                )

                if not palabra_devuelta:
                    continue

                if palabra_devuelta in mapa_respuestas:
                    advertencias.append(
                        f"Palabra repetida en respuesta: "
                        f"{palabra_devuelta}, {nombre_modelo}, "
                        f"{condicion}, lote {lote}, repetición {repeticion}."
                    )

                mapa_respuestas[palabra_devuelta] = respuesta

            # Detectar palabras modificadas por el modelo.
            conjunto_palabras_esperadas = {
                elemento["palabra"] for elemento in esperadas
            }

            sobran = [
                p for p in mapa_respuestas
                if p not in conjunto_palabras_esperadas
            ]

            faltan = [
                p for p in conjunto_palabras_esperadas
                if p not in mapa_respuestas
            ]

            if sobran or faltan:
                advertencias.append(
                    f"{nombre_modelo}/{condicion}/lote{lote}/"
                    f"rep{repeticion}: faltan {faltan} / "
                    f"el modelo devolvió {sobran}"
                )

        if len(esperadas) != 50:
            advertencias.append(
                f"El prompt de {nombre_modelo}/{condicion}/"
                f"lote{lote}/rep{repeticion} contiene "
                f"{len(esperadas)} palabras esperadas."
            )

        for elemento in esperadas:
            identificador = elemento["id"]
            palabra = elemento["palabra"]

            if palabra not in oro:
                raise KeyError(
                    f"La palabra {palabra!r} del prompt "
                    "no aparece en el corpus de referencia."
                )

            if tiene_ids:
                respuesta = mapa_respuestas.get(identificador)
            else:
                respuesta = mapa_respuestas.get(palabra)

            referencia = oro[palabra]
            evaluacion = evaluar_campos(referencia, respuesta)

            palabra_devuelta = (
                normalizar(respuesta.get("palabra", ""))
                if respuesta else ""
            )

            if respuesta:
                silabeo_llm = respuesta.get("silabeo", "")
                tonica_llm = respuesta.get("tonica", "")
                pretonica_llm = respuesta.get("pretonica", "")
            else:
                silabeo_llm = ""
                tonica_llm = ""
                pretonica_llm = ""

            filas.append({
                "corrida": numero,
                "carpeta_prompts": registro.get("carpeta_prompts", ""),
                "sistema": nombre_modelo,
                "modelo": registro.get("modelo", ""),
                "condicion": condicion,
                "lote": lote,
                "repeticion": repeticion,
                "id": identificador,
                "palabra": palabra,
                "palabra_devuelta": palabra_devuelta,
                "palabra_coincide": (
                    int(palabra_devuelta == palabra)
                    if respuesta and palabra_devuelta
                    else None
                ),
                "categoria": referencia["cat"],
                "silabeo_oro": referencia["silabeo"],
                "silabeo_pylabeador": referencia["silabeo_pylabeador"],
                "silabeo_silabeador": referencia["silabeo_silabeador"],
                "tonica_oro": referencia["tonica"],
                "tonica_pylabeador": referencia["tonica_pylabeador"],
                "tonica_silabeador": referencia["tonica_silabeador"],
                "pretonica_oro": referencia["pretonica"],
                "conflictiva": referencia["conflictiva"],
                "silabeo_llm": silabeo_llm,
                "tonica_llm": tonica_llm,
                "pretonica_llm": pretonica_llm,
                **evaluacion,
            })

    return filas, advertencias



# ============================================================
# LÍNEA BASE DEL SILABEADOR
# ============================================================

def agregar_linea_base(oro):
    filas = []

    for palabra, referencia in oro.items():
        silabeo, tonica, pretonica = base.analizar(palabra)

        evaluacion = evaluar_campos(
            referencia,
            {
                "silabeo": silabeo,
                "tonica": tonica,
                "pretonica": pretonica,
            }
        )

        filas.append({
            "corrida": "base",
            "carpeta_prompts": "",
            "sistema": BASE,
            "modelo": BASE,
            "condicion": "base",
            "lote": 0,
            "repeticion": 1,
            "id": "",
            "palabra": palabra,
            "palabra_devuelta": palabra,
            "palabra_coincide": 1,
            "categoria": referencia["cat"],
            "silabeo_oro": referencia["silabeo"],
            "silabeo_pylabeador": referencia["silabeo_pylabeador"],
            "silabeo_silabeador": referencia["silabeo_silabeador"],
            "tonica_oro": referencia["tonica"],
            "tonica_pylabeador": referencia["tonica_pylabeador"],
            "tonica_silabeador": referencia["tonica_silabeador"],
            "pretonica_oro": referencia["pretonica"],
            "conflictiva": referencia["conflictiva"],
            "silabeo_llm": silabeo,
            "tonica_llm": tonica,
            "pretonica_llm": pretonica,
            **evaluacion,
        })

    return filas


# ============================================================
# INFORME Y EJECUCIÓN
# ============================================================



def mostrar_resumen(df):
    print("\nRESUMEN GENERAL DE COINCIDENCIAS (%)")
    print("-" * 90)

    modelos = df[df["sistema"] != BASE].copy()

    if modelos.empty:
        print("No hay respuestas de modelos para resumir.")
        return

    metricas = {
        "silabeo_ok": "Oro",
        "silabeo_pylabeador_ok": "Pylabeador",
        "silabeo_silabeador_ok": "Silabeador",
        "tonica_ok": "Tónica oro",
        "tonica_pylabeador_ok": "Tónica pylabeador",
        "tonica_silabeador_ok": "Tónica silabeador",
        "estricta_ok": "Exactitud estricta",
        "tonica_pos_ok": "Tónica por posición desde el final",
        "pretonica_condicionada_ok": "Pretónica condicionada",
    }

    def resumir(grupo):
        resultado = {
            "casos": len(grupo),
            "respondidas": int(grupo["respondida"].sum()),
        }

        for columna, nombre in metricas.items():
            resultado[nombre] = round(
                grupo[columna].mean() * 100, 2
            )

        sin_conflictos = grupo[grupo["conflictiva"] == 0]

        for columna, nombre in [
            ("silabeo_ok", "Oro sin conflictos"),
            ("silabeo_pylabeador_ok", "Pylabeador sin conflictos"),
            ("silabeo_silabeador_ok", "Silabeador sin conflictos"),
        ]:
            resultado[nombre] = (
                round(sin_conflictos[columna].mean() * 100, 2)
                if not sin_conflictos.empty
                else None
            )

        resultado["casos_evaluables_pretonica"] = int(
            grupo["pretonica_evaluable"].sum()
        )

        return pd.Series(resultado)

    resumen_general = (
        modelos
        .groupby(["sistema", "condicion"], dropna=False)
        .apply(resumir, include_groups=False)
        .reset_index()
    )

    print(resumen_general.to_string(index=False))

    print("\nRESUMEN POR CATEGORÍA (%)")
    print("-" * 90)

    resumen_categoria = (
        modelos
        .groupby(
            ["sistema", "condicion", "categoria"],
            dropna=False
        )
        .apply(resumir, include_groups=False)
        .reset_index()
    )

    print(resumen_categoria.to_string(index=False))

    print("\nCASOS CONFLICTIVOS")
    conflictivas = (
        df[["palabra", "silabeo_oro",
            "silabeo_pylabeador", "silabeo_silabeador",
            "categoria", "conflictiva"]]
        .drop_duplicates(subset=["palabra"])
    )

    conflictivas = conflictivas[conflictivas["conflictiva"] == 1]

    print(f"Total de palabras conflictivas: {len(conflictivas)}")

    if not conflictivas.empty:
        print(
            conflictivas.drop(columns=["conflictiva"])
            .to_string(index=False)
        )



def main():
    parser = argparse.ArgumentParser(
        description="Compara una corrida de respuestas API con el corpus."
    )

    parser.add_argument(
        "--corrida",
        required=True,
        choices=CORRIDAS.keys(),
        help="Corrida que se procesará: 03, 04, 05 o 06."
    )

    parser.add_argument(
        "--corpus",
        default=str(CORPUS_DEFAULT),
        help="Ruta del corpus Excel."
    )

    args = parser.parse_args()

    ruta_corpus = Path(args.corpus)

    if not ruta_corpus.is_absolute():
        ruta_corpus = RAIZ / ruta_corpus

    if not ruta_corpus.exists():
        raise FileNotFoundError(
            f"No se encuentra el corpus: {ruta_corpus}"
        )

    print(f"Proyecto: {RAIZ}")
    print(f"Corrida seleccionada: {args.corrida}")
    print(f"Carpeta: {CORRIDAS[args.corrida]}")
    print(f"Corpus: {ruta_corpus}")

    oro = cargar_oro(ruta_corpus)

    print(f"\nPalabras únicas en el corpus: {len(oro)}")

    filas, advertencias = procesar_corrida(args.corrida, oro)

    # Se agrega la línea base una sola vez.
    filas.extend(agregar_linea_base(oro))

    df = pd.DataFrame(filas)

    CARPETA_PROCESADOS.mkdir(parents=True, exist_ok=True)

    marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S")

    salida = (
        CARPETA_PROCESADOS
        / f"comparacion_detalle_corrida_{args.corrida}_{marca_tiempo}.csv"
    )

    df.to_csv(
        salida,
        index=False,
        encoding="utf-8-sig"
    )

    print(f"\nArchivo generado: {salida}")
    print(f"Filas totales: {len(df)}")

    print("\nRESPUESTAS FALTANTES")
    faltantes = df[
        (df["sistema"] != BASE)
        & (df["respondida"] == 0)
    ]

    print(f"Total: {len(faltantes)}")

    if not faltantes.empty:
        print(
            faltantes[
                ["sistema", "condicion", "lote", "repeticion", "palabra"]
            ].to_string(index=False)
        )

    mostrar_resumen(df)

    if advertencias:
        print("\nADVERTENCIAS")
        for advertencia in advertencias:
            print("-", advertencia)

    print("\nProceso terminado. Los archivos originales no fueron modificados.")


if __name__ == "__main__":
    main()
