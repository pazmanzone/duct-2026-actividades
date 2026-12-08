
import os
import requests
from dotenv import load_dotenv

# Leer las variables del archivo .env
load_dotenv()

base_url = os.getenv("CCAD_BASE_URL")
api_key = os.getenv("CCAD_API_KEY")

if not base_url or not api_key:
    raise ValueError("Falta la URL o la clave API en el archivo .env")

# Consultar los modelos disponibles
respuesta = requests.get(
    f"{base_url.rstrip('/')}/models",
    headers={"Authorization": f"Bearer {api_key}"},
    timeout=30
)

print("Código de respuesta:", respuesta.status_code)

if respuesta.ok:
    modelos = respuesta.json()

    print("\nModelos disponibles:\n")

    for modelo in modelos.get("data", []):
        print(modelo.get("id"))
else:
    print("No se pudo conectar.")
    print(respuesta.text[:1000])
