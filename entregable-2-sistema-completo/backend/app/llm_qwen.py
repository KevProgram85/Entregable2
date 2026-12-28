import os
import re
import threading
from typing import Literal

MODEL_ID = os.getenv("QWEN_MODEL_ID", "Qwen/Qwen3-1.7B")
USE_MOCK_LLM = os.getenv("USE_MOCK_LLM", "false").lower() in ("1", "true", "yes")

_TOKENIZER = None
_MODEL = None
_LOCK = threading.Lock()
_CACHE_SECCIONES: dict[tuple[str, str], tuple[str, str]] = {}

_ESTADO_IA = {
    "modo": "MOCK_RAPIDO" if USE_MOCK_LLM else "MODELO_REAL",
    "modelo_id": MODEL_ID,
    "estado": "LISTO" if USE_MOCK_LLM else "PENDIENTE_CARGA",
    "dispositivo": "mock" if USE_MOCK_LLM else "desconocido",
    "detalle": (
        "Modo rápido activado (USE_MOCK_LLM=true)."
        if USE_MOCK_LLM
        else "El modelo se cargará al iniciar o en la primera solicitud."
    ),
}


# Excepción personalizada para fallos al cargar el modelo o generar respuestas inválidas.
class ErrorGeneracionIA(Exception):
    """Error controlado cuando Qwen/Qwen3-1.7B falla o devuelve una salida inválida."""


# Devuelve una copia del diccionario con el estado actual del motor de IA.
def obtener_estado_ia() -> dict:
    return dict(_ESTADO_IA)


# Carga y cachea el tokenizador y el modelo Qwen en CPU o GPU usando un lock por hilos.
def _cargar_modelo():
    global _TOKENIZER, _MODEL
    if _TOKENIZER is not None and _MODEL is not None:
        return _TOKENIZER, _MODEL

    with _LOCK:
        if _TOKENIZER is not None and _MODEL is not None:
            return _TOKENIZER, _MODEL

        _ESTADO_IA["estado"] = "CARGANDO_O_DESCARGANDO"
        _ESTADO_IA["detalle"] = f"Descargando/cargando pesos de {MODEL_ID} en memoria..."

        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            _ESTADO_IA["estado"] = "ERROR"
            _ESTADO_IA["detalle"] = "Faltan dependencias torch/transformers."
            raise ErrorGeneracionIA(
                "Faltan dependencias de IA ('torch' y 'transformers'). Instálalas o usa USE_MOCK_LLM=true."
            ) from exc

        try:
            tiene_cuda = torch.cuda.is_available()
            if not tiene_cuda:
                # Optimizar hilos de CPU en laptops Windows
                num_cores = os.cpu_count() or 4
                torch.set_num_threads(max(1, min(num_cores, 8)))

            dtype = (
                torch.float16
                if tiene_cuda
                else torch.bfloat16
                if hasattr(torch, "bfloat16")
                else torch.float32
            )
            tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
            model = AutoModelForCausalLM.from_pretrained(
                MODEL_ID,
                dtype=dtype,
                low_cpu_mem_usage=True,
                device_map="auto" if tiene_cuda else None,
            )
            if not tiene_cuda:
                model.to("cpu")
            model.eval()

            _TOKENIZER = tokenizer
            _MODEL = model
            dispositivo = str(model.device)
            _ESTADO_IA["estado"] = "LISTO"
            _ESTADO_IA["dispositivo"] = dispositivo
            _ESTADO_IA["detalle"] = f"Modelo {MODEL_ID} cargado y listo en {dispositivo}."
            return _TOKENIZER, _MODEL
        except Exception as exc:
            _ESTADO_IA["estado"] = "ERROR"
            _ESTADO_IA["detalle"] = str(exc)
            raise ErrorGeneracionIA(f"No se pudo cargar el modelo '{MODEL_ID}': {exc}") from exc


# Lanza la carga del modelo en un hilo en segundo plano al iniciar la app (si no es mock).
def precargar_modelo_en_segundo_plano() -> None:
    if USE_MOCK_LLM:
        return
    hilo = threading.Thread(target=_cargar_modelo_seguro, daemon=True)
    hilo.start()


# Intenta precargar el modelo en segundo plano sin romper el arranque si ocurre un error.
def _cargar_modelo_seguro() -> None:
    try:
        _cargar_modelo()
    except Exception:
        pass


# Limpia etiquetas <think>, markdown, encabezados y recorta el texto al límite máximo.
def _limpiar_texto_generado(texto: str, max_chars: int = 850) -> str:
    limpio = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL | re.IGNORECASE)
    limpio = re.sub(r"</?think>", "", limpio, flags=re.IGNORECASE)
    limpio = limpio.replace("**", "")
    limpio = re.sub(r"^\s*#+\s*", "", limpio, flags=re.MULTILINE)
    limpio = re.sub(
        r"^(Conclusiones?|Recomendaciones?\s*técnicas?)\s*:\s*",
        "",
        limpio.strip(),
        flags=re.IGNORECASE,
    )
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    if len(limpio) > max_chars:
        corte = limpio[:max_chars].rsplit(".", 1)[0]
        limpio = (corte + ".") if corte else limpio[:max_chars].strip()
    return limpio


# Verifica que el texto tenga longitud mínima y palabras frecuentes en español.
def _parece_espanol(texto: str) -> bool:
    if len(texto.strip()) < 25:
        return False
    palabras_es = {
        "el", "la", "los", "las", "de", "del", "en", "que", "se", "por",
        "para", "con", "una", "uno", "sistema", "red", "proceso", "datos",
        "equipo", "evaluación", "revisión", "mediante", "operativo", "mejora",
    }
    tokens = set(re.findall(r"[a-záéíóúñü]+", texto.lower()))
    return len(tokens & palabras_es) >= 2


# Genera conclusiones o recomendaciones simuladas sin usar el modelo real (modo mock).
def _generar_mock_controlado(
    tipo: Literal["conclusiones", "recomendaciones"], titulo: str, cuerpo: str
) -> str:
    oraciones = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cuerpo.strip()) if s.strip()]
    base = oraciones[0] if oraciones else cuerpo[:220]
    if tipo == "conclusiones":
        return (
            f"Con base en el informe '{titulo}', se concluye que "
            f"{base[0].lower() + base[1:] if len(base) > 1 else base} "
            "Los hallazgos técnicos permiten identificar el estado operativo actual y los puntos críticos de atención."
        )
    return (
        f"Respecto a '{titulo}', se recomienda implementar acciones correctivas priorizadas, estandarizar "
        "los registros de control operativo y programar una auditoría de seguimiento en el corto plazo."
    )


# Construye los prompts de sistema y usuario según el tipo de sección y metadatos del informe.
def _construir_prompts(
    tipo: Literal["conclusiones", "recomendaciones"], metadatos: dict, cuerpo: str
) -> tuple[str, str]:
    contexto = (
        f"Código: {metadatos.get('codigo_informe', '')}\n"
        f"Título: {metadatos.get('titulo', '')}\n"
        f"Área: {metadatos.get('area', '')}\n"
        f"Sede: {metadatos.get('sede', '')}\n"
        f"Prioridad: {metadatos.get('prioridad', '')}\n"
        f"Cuerpo del informe:\n{cuerpo}"
    )
    if tipo == "conclusiones":
        system_prompt = (
            "Eres un analista técnico empresarial. Redacta exclusivamente las CONCLUSIONES del informe en español "
            "a partir del cuerpo proporcionado. Sé claro, objetivo y conciso (1 párrafo de 2 a 3 oraciones). "
            "No uses asteriscos ni texto fuera del español."
        )
        user_prompt = f"Redacta las conclusiones técnicas en español para este informe:\n\n{contexto}"
    else:
        system_prompt = (
            "Eres un consultor técnico empresarial. Redacta exclusivamente las RECOMENDACIONES accionables en español "
            "a partir del cuerpo proporcionado. No repitas conclusiones; propone 3 medidas concretas y breves."
        )
        user_prompt = f"Redacta las recomendaciones técnicas en español para este informe:\n\n{contexto}"
    return system_prompt, user_prompt


# Genera una sección (conclusiones o recomendaciones) con Qwen o mock, con reintentos y validación.
def generar_seccion_con_qwen(
    tipo: Literal["conclusiones", "recomendaciones"],
    metadatos: dict,
    cuerpo: str,
    max_reintentos: int = 1,
    max_new_tokens: int = 110,
) -> str:
    if USE_MOCK_LLM:
        return _generar_mock_controlado(tipo, metadatos.get("titulo", ""), cuerpo)

    tokenizer, model = _cargar_modelo()
    system_prompt, user_prompt = _construir_prompts(tipo, metadatos, cuerpo)

    ultimo_error = ""
    for _ in range(1, max_reintentos + 2):
        try:
            import torch

            mensajes = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            if hasattr(tokenizer, "apply_chat_template"):
                try:
                    texto_entrada = tokenizer.apply_chat_template(
                        mensajes,
                        tokenize=False,
                        add_generation_prompt=True,
                        enable_thinking=False,
                    )
                except TypeError:
                    texto_entrada = tokenizer.apply_chat_template(
                        mensajes,
                        tokenize=False,
                        add_generation_prompt=True,
                    )
            else:
                texto_entrada = f"{system_prompt}\n\n{user_prompt}\n\nRespuesta:"

            inputs = tokenizer(texto_entrada, return_tensors="pt").to(model.device)
            with torch.inference_mode():
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    repetition_penalty=1.1,
                )
            nuevos_tokens = outputs[0][inputs["input_ids"].shape[1]:]
            decodificado = tokenizer.decode(nuevos_tokens, skip_special_tokens=True)
            limpio = _limpiar_texto_generado(decodificado)

            if limpio and _parece_espanol(limpio):
                return limpio
            ultimo_error = "Salida vacía, demasiado corta o no redactada en español."
        except Exception as exc:
            ultimo_error = str(exc)

    raise ErrorGeneracionIA(
        f"No se pudo generar '{tipo}' tras {max_reintentos + 1} intentos con {MODEL_ID}: {ultimo_error}"
    )


# Obtiene de caché o genera y guarda conclusiones y recomendaciones para un informe.
def generar_conclusiones_y_recomendaciones(
    metadatos: dict,
    cuerpo: str,
    forzar_regenerar: bool = False,
) -> tuple[str, str]:
    clave = (metadatos.get("codigo_informe", ""), cuerpo)
    if not forzar_regenerar and clave in _CACHE_SECCIONES:
        return _CACHE_SECCIONES[clave]

    conclusiones = generar_seccion_con_qwen("conclusiones", metadatos, cuerpo)
    recomendaciones = generar_seccion_con_qwen("recomendaciones", metadatos, cuerpo)
    _CACHE_SECCIONES[clave] = (conclusiones, recomendaciones)
    return conclusiones, recomendaciones