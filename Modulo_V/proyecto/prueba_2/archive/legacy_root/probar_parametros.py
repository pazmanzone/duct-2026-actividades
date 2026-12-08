
import os
from dotenv import load_dotenv
from openai import OpenAI

# --------------------------------------------------
# 1. CONEXIÓN CON LA API
# --------------------------------------------------

load_dotenv()

cliente = OpenAI(
    base_url=os.getenv("CCAD_BASE_URL"),
    api_key=os.getenv("CCAD_API_KEY")
)

# --------------------------------------------------
# 2. IDENTIFICADORES DE LOS MODELOS
# --------------------------------------------------

gemma = "vllm/gemma4-26b"
qwen = "vllm/qwen3.8"

modelos = {
    "GEMMA": gemma,
    "QWEN": qwen
}

# --------------------------------------------------
# 3. PROMPT DE PRUEBA
# --------------------------------------------------

prompt = """
Separá en sílabas la palabra "país".

Respondé únicamente con este formato JSON:
{"palabra": "...", "silabeo": "...", "tonica": "...", "pretonica": "..."}
"""

# --------------------------------------------------
# 4. FUNCIÓN PARA EJECUTAR UNA PRUEBA
# --------------------------------------------------

def probar(nombre, modelo, prompt, extra=None, response_format=None):

    print("\n" + "=" * 65)
    print(nombre)
    print("Modelo:", modelo)
    print("=" * 65)

    parametros = {
        "model": modelo,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0,
        "seed": 1234
    }

    if extra is not None:
        parametros["extra_body"] = extra

    if response_format is not None:
        parametros["response_format"] = response_format

    try:
        respuesta = cliente.chat.completions.create(**parametros)

        print("ESTADO: CONSULTA EXITOSA")
        print("RESPUESTA:")
        print(respuesta.choices[0].message.content)

    except Exception as e:
        print("ESTADO: ERROR")
        print(type(e).__name__)
        print(str(e))


# --------------------------------------------------
# 5. CONFIGURACIÓN COMÚN
# --------------------------------------------------

extra_sin_razonamiento = {
    "chat_template_kwargs": {
        "enable_thinking": False
    }
}

formato_json = {
    "type": "json_object"
}


# --------------------------------------------------
# 6. EJECUTAR LAS PRUEBAS CON LOS DOS MODELOS
# --------------------------------------------------

for nombre, modelo in modelos.items():

    print("\n\n")
    print("#" * 65)
    print("COMENZANDO PRUEBAS DE", nombre)
    print("#" * 65)

    # PRUEBA A: desactivar razonamiento
    probar(
        nombre=f"{nombre} - PRUEBA A: enable_thinking=False",
        modelo=modelo,
        prompt=prompt,
        extra=extra_sin_razonamiento
    )

    # PRUEBA B: instrucción /no_think
    probar(
        nombre=f"{nombre} - PRUEBA B: /no_think",
        modelo=modelo,
        prompt=prompt + "\n/no_think"
    )

    # PRUEBA C: respuesta JSON estructurada
    probar(
        nombre=f"{nombre} - PRUEBA C: response_format JSON",
        modelo=modelo,
        prompt=prompt,
        response_format=formato_json
    )

    # PRUEBA D: configuración combinada
    probar(
        nombre=f"{nombre} - PRUEBA D: configuración combinada",
        modelo=modelo,
        prompt=prompt,
        extra=extra_sin_razonamiento,
        response_format=formato_json
    )

print("\n\n")
print("=" * 65)
print("TODAS LAS PRUEBAS FINALIZADAS")
print("=" * 65)

