import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(dotenv_path=RAIZ / ".env")

cliente = OpenAI(
    base_url=os.getenv("CCAD_BASE_URL"),
    api_key=os.getenv("CCAD_API_KEY")
)

ruta_prompt = RAIZ / "prompts" / "01_originales" / "lote1_minima.txt"

with open(ruta_prompt, "r", encoding="utf-8") as archivo:
    prompt = archivo.read()

print("Iniciando una consulta de prueba a Qwen...")

try:
    respuesta = cliente.chat.completions.create(
        model="vllm/qwen4-35b",
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.0,
        seed=1234,
        extra_body={
            "chat_template_kwargs": {
                "enable_thinking": False
            }
        }
    )

    print("\nCONSULTA EXITOSA")
    print(respuesta.choices[0].message.content)

except Exception as e:
    print("\nCONSULTA FALLIDA")
    print("Tipo:", type(e).__name__)
    print("Mensaje:", repr(str(e)))

    if getattr(e, "response", None) is not None:
        print("Respuesta del servidor:")
        print(e.response.text)

    if getattr(e, "body", None) is not None:
        print("Cuerpo del error:")
        print(e.body)