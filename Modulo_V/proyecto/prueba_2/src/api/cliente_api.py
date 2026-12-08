
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


# ---------------------------------------------------------
# 1. CONFIGURACIÓN
# ---------------------------------------------------------

# Raíz del proyecto: prueba_2/
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]

# Cargar explícitamente el .env de la raíz
ARCHIVO_ENV = RAIZ_PROYECTO / ".env"
load_dotenv(dotenv_path=ARCHIVO_ENV)

BASE_URL = os.getenv("CCAD_BASE_URL")
API_KEY = os.getenv("CCAD_API_KEY")

if not BASE_URL or not API_KEY:
    raise ValueError(
        f"Falta CCAD_BASE_URL o CCAD_API_KEY en {ARCHIVO_ENV}"
    )


# ---------------------------------------------------------
# 2. CLIENTE
# ---------------------------------------------------------

cliente = OpenAI(
    base_url=BASE_URL,
    api_key=API_KEY
)


# ---------------------------------------------------------
# 3. FUNCIÓN DE CONSULTA
# ---------------------------------------------------------

def consultar(modelo, prompt, temperatura=0.0, semilla=1234, extra=None):
    """
    Envía un prompt al modelo seleccionado y devuelve
    la respuesta completa de la API.
    """

    parametros = {
        "model": modelo,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": temperatura,
        "seed": semilla
    }

    if extra:
        parametros["extra_body"] = extra

    respuesta = cliente.chat.completions.create(**parametros)

    return respuesta
