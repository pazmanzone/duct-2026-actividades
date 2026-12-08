import os
from dotenv import load_dotenv
from openai import OpenAI

# Cargar las variables del archivo .env
load_dotenv()

# Obtener los datos de conexión
BASE_URL = os.getenv("CCAD_BASE_URL")
API_KEY = os.getenv("CCAD_API_KEY")

if not BASE_URL or not API_KEY:
    raise ValueError("Falta CCAD_BASE_URL o CCAD_API_KEY en el archivo .env")

# Crear el cliente
cliente = OpenAI(
    base_url=BASE_URL,
    api_key=API_KEY
)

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