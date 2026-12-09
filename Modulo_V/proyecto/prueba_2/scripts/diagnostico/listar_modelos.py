import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

# Raíz del proyecto
RAIZ = Path(__file__).resolve().parents[1]

# Cargar las credenciales desde el .env de la raíz
load_dotenv(dotenv_path=RAIZ / ".env")

cliente = OpenAI(
    base_url=os.getenv("CCAD_BASE_URL"),
    api_key=os.getenv("CCAD_API_KEY")
)

modelos = cliente.models.list()

print("MODELOS DISPONIBLES:\n")

for modelo in modelos.data:
    print(modelo.id)