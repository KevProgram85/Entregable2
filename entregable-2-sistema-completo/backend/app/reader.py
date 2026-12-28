from pathlib import Path


# ==============================================================================
# BLOQUE DE ERROR 1: EXCEPCION PERSONALIZADA ErrorLecturaInforme
# ------------------------------------------------------------------------------
# ¿QUE GUARDA ESTA EXCEPCION?
# - 'codigo': el codigo de informe que se intento leer.
# - 'motivo': mensaje claro en espanol explicando que fallo.
# - 'status_code': codigo HTTP sugerido (400, 404 o 422; por defecto 400).
#
# ¿QUE BOTA / COMO SE MANEJA?
# Cuando leer_cuerpo_informe() detecta un problema con el codigo o el archivo
# .txt, lanza ErrorLecturaInforme. Luego 'main.py' la atrapa y responde al
# cliente HTTP con ese mismo status_code y 'detail' igual al motivo.
# ==============================================================================
class ErrorLecturaInforme(Exception):
    """Excepción controlada cuando falla la lectura del archivo .txt del informe."""

    def __init__(self, codigo: str, motivo: str, status_code: int = 400):
        self.codigo = codigo
        self.motivo = motivo
        self.status_code = status_code
        super().__init__(f"[{codigo}] {motivo}")


##FUNCION DONDE SE VE EL ERROR DE CODIGO INEXISTENTE
def leer_cuerpo_informe(codigo_informe: str, directorio_base: Path) -> str:
    # ==========================================================================
    # BLOQUE DE ERROR 2: CODIGO VACIO O SOLO ESPACIOS (HTTP 400)
    # --------------------------------------------------------------------------
    # Si llegan "" o "   ", codigo_limpio queda vacio.
    # ¿QUE BOTA? Lanza ErrorLecturaInforme con status_code=400 y motivo:
    # "El código de informe está vacío." (no llega a buscar ningun archivo).
    # ==========================================================================
    codigo_limpio = codigo_informe.strip()
    if not codigo_limpio:
        raise ErrorLecturaInforme(
            codigo_informe,
            "El código de informe está vacío.",
            status_code=400,
        )

    ruta_archivo = directorio_base / f"{codigo_limpio}.txt"

    # ==========================================================================
    # BLOQUE DE ERROR 3: ARCHIVO .txt INEXISTENTE (HTTP 404)
    # --------------------------------------------------------------------------
    # Si el archivo '<codigo_limpio>.txt' no existe en 'directorio_base' o no
    # es un archivo regular (por ejemplo, si el codigo no tiene su texto).
    # ¿QUE BOTA? Lanza ErrorLecturaInforme con status_code=404 y motivo:
    # "No existe el archivo de texto '<nombre_archivo>'."
    # ==========================================================================
    # 1. Archivo inexistente
    if not ruta_archivo.exists() or not ruta_archivo.is_file():
        raise ErrorLecturaInforme(
            codigo_limpio,
            f"No existe el archivo de texto '{ruta_archivo.name}'.",
            status_code=404,
        )

    # ==========================================================================
    # BLOQUE DE ERROR 4: CODIFICACION INVALIDA / NO UTF-8 (HTTP 422)
    # --------------------------------------------------------------------------
    # Intenta leer el archivo exigiendo codificacion 'utf-8'.
    # Si el .txt esta guardado en otra codificacion incompatible (ej. bytes
    # corruptos o ANSI/Latin-1 con caracteres invalidos en UTF-8), Python lanza
    # UnicodeDecodeError.
    # ¿QUE BOTA? Atrapa UnicodeDecodeError y lanza ErrorLecturaInforme con
    # status_code=422 y motivo:
    # "Codificación inválida en '<nombre_archivo>' (debe ser UTF-8): <exc.reason>."
    # ==========================================================================
    # 2. Codificación inválida (se exige UTF-8)
    try:
        contenido = ruta_archivo.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ErrorLecturaInforme(
            codigo_limpio,
            f"Codificación inválida en '{ruta_archivo.name}' (debe ser UTF-8): {exc.reason}.",
            status_code=422,
        ) from exc

    # ==========================================================================
    # BLOQUE DE ERROR 5: ARCHIVO VACIO O SOLO CON ESPACIOS/SALTOS (HTTP 422)
    # --------------------------------------------------------------------------
    # Si el archivo existe y es UTF-8, pero no tiene texto util (esta vacio o
    # solo tiene espacios, '\n' o '\t'), 'contenido.strip()' queda vacio.
    # ¿QUE BOTA? Lanza ErrorLecturaInforme con status_code=422 y motivo:
    # "El archivo '<nombre_archivo>' está vacío."
    # ==========================================================================
    # 3. Archivo vacío o solo con espacios en blanco
    if not contenido.strip():
        raise ErrorLecturaInforme(
            codigo_limpio,
            f"El archivo '{ruta_archivo.name}' está vacío.",
            status_code=422,
        )

    return contenido.strip()