from pathlib import Path
from docxtpl import DocxTemplate


# ==============================================================================
# BLOQUE DE ERRORES EN doc_generator.py (NO TIENE try/except PROPIO)
# ------------------------------------------------------------------------------
# A diferencia de reader.py y llm_qwen.py, esta funcion NO atrapa excepciones:
# si algo falla aqui dentro, el error SUBE directamente hasta main.py
# (al endpoint POST /informes/generar).
#
# ¿QUE PUEDE FALLAR EN CADA LINEA Y QUE BOTA?
# 1) salida_path.parent.mkdir(parents=True, exist_ok=True)
#    - Falla con PermissionError / OSError si no hay permisos para crear la
#      carpeta 'outputs/' o el disco esta lleno/protegido.
#
# 2) doc = DocxTemplate(str(plantilla_path))
#    - Falla con FileNotFoundError / PackageNotFoundError si la plantilla no
#      existe (aunque main.py ya valida antes con PLANTILLA_PATH.exists() y
#      bota HTTP 500) o si el archivo .docx esta danado/corrupto.
#
# 3) doc.render(contexto)
#    - Falla con errores de Jinja2 (TemplateSyntaxError, UndefinedError, etc.)
#      si la plantilla Word tiene una etiqueta mal escrita, por ejemplo
#      {{ titulo } en vez de {{ titulo }}.
#
# 4) doc.save(str(salida_path))
#    - Falla con PermissionError si el archivo 'outputs/INF-2026-001.docx' YA
#      ESTA ABIERTO en Microsoft Word (muy comun en Windows), o si no hay
#      espacio en disco.
#
# ¿QUE BOTA LA API SI ALGO DE ESTO FALLA?
# - Como ni doc_generator.py ni main.py envuelven esta llamada en try/except,
#   FastAPI devuelve un error HTTP 500 (Internal Server Error) y NO se ejecuta
#   la siguiente linea de main.py (registrar_historial_db), por lo que ese
#   intento fallido no queda guardado en la tabla 'historial_generacion'.
# ==============================================================================
def generar_docx_informe(
    plantilla_path: Path,
    salida_path: Path,
    contexto: dict,
) -> Path:
    salida_path.parent.mkdir(parents=True, exist_ok=True)
    doc = DocxTemplate(str(plantilla_path))
    doc.render(contexto)
    doc.save(str(salida_path))
    return salida_path
