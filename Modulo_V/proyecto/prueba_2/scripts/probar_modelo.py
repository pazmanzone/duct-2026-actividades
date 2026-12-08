
from src.api.cliente_api import consultar

# Identificadores de los modelos
gemma = "vllm/gemma4-26b"
qwen = "vllm/qwen3.8"

prompt = "Respondé únicamente: CONEXIÓN EXITOSA"

# Consultar Gemma
print("\n===== GEMMA =====")

respuesta_gemma = consultar(
    modelo=gemma,
    prompt=prompt,
    temperatura=0.0,
    semilla=1234
)

print("Modelo:", respuesta_gemma.model)
print("Respuesta:", respuesta_gemma.choices[0].message.content)


# Consultar Qwen
print("\n===== QWEN =====")

respuesta_qwen = consultar(
    modelo=qwen,
    prompt=prompt,
    temperatura=0.0,
    semilla=1234
)

print("Modelo:", respuesta_qwen.model)
print("Respuesta:", respuesta_qwen.choices[0].message.content)
