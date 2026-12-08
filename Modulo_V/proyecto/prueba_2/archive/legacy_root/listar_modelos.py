
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

cliente = OpenAI(
    base_url=os.getenv("CCAD_BASE_URL"),
    api_key=os.getenv("CCAD_API_KEY")
)

modelos = cliente.models.list()

print("MODELOS DISPONIBLES:\n")

for modelo in modelos.data:
    print(modelo.id)
