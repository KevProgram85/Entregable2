import os
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import psycopg

from app.doc_generator import generar_docx_informe
from app.llm_qwen import (
    ErrorGeneracionIA,
    MODEL_ID,
    USE_MOCK_LLM,
    generar_conclusiones_y_recomendaciones,
    obtener_estado_ia,
    precargar_modelo_en_segundo_plano,
)
from app.reader import ErrorLecturaInforme, leer_cuerpo_informe

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()

TEXTOS_DIR = BASE_DIR / "data" / "textos"
PLANTILLA_PATH = BASE_DIR / "templates" / "plantilla_informe.docx"
SALIDAS_DIR = BASE_DIR / "outputs"
SALIDAS_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:kevinmago19@localhost:5432/informes_empresa_db",
)


# Dispara la precarga del modelo en segundo plano al iniciar la aplicación FastAPI.
@asynccontextmanager
async def lifespan(app: FastAPI):
    precargar_modelo_en_segundo_plano()
    yield


app = FastAPI(
    title="Sistema de Generación de Informes con IA (Qwen3-1.7B)",
    version="2.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Esquema de entrada para solicitar previsualización o generación de un informe.
class SolicitudGeneracion(BaseModel):
    codigo_informe: str
    forzar_regenerar: bool = False


# Busca y devuelve los metadatos de un informe específico desde PostgreSQL por su código.
def obtener_informe_db(codigo_informe: str) -> dict | None:
    query = """
        SELECT id, codigo_informe, titulo, fecha_emision, area, solicitante,
               responsable, sede, prioridad, tipo_informe, estado
        FROM informes
        WHERE codigo_informe = %s
    """
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (codigo_informe.strip(),))
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "codigo_informe": row[1],
                "titulo": row[2],
                "fecha_emision": str(row[3]),
                "area": row[4],
                "solicitante": row[5],
                "responsable": row[6],
                "sede": row[7],
                "prioridad": row[8],
                "tipo_informe": row[9],
                "estado": row[10],
            }


# Lista todos los informes registrados en PostgreSQL junto con el total de veces generados.
def listar_informes_db() -> list[dict]:
    query = """
        SELECT i.codigo_informe, i.titulo, i.fecha_emision, i.area,
               i.solicitante, i.responsable, i.sede, i.prioridad,
               i.tipo_informe, i.estado, COUNT(h.id) AS total_generaciones
        FROM informes i
        LEFT JOIN historial_generacion h ON i.id = h.informe_id
        GROUP BY i.id
        ORDER BY i.codigo_informe ASC
    """
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            return [
                {
                    "codigo_informe": r[0],
                    "titulo": r[1],
                    "fecha_emision": str(r[2]),
                    "area": r[3],
                    "solicitante": r[4],
                    "responsable": r[5],
                    "sede": r[6],
                    "prioridad": r[7],
                    "tipo_informe": r[8],
                    "estado": r[9],
                    "total_generaciones": r[10],
                }
                for r in rows
            ]


# Consulta los últimos registros del historial de generación e indica si el .docx existe en disco.
def listar_historial_db(limite: int = 20) -> list[dict]:
    query = """
        SELECT h.id, i.codigo_informe, i.titulo, i.sede, i.prioridad,
               h.archivo_generado, h.modelo_ia, h.estado_generacion, h.generado_en
        FROM historial_generacion h
        INNER JOIN informes i ON i.id = h.informe_id
        ORDER BY h.generado_en DESC
        LIMIT %s
    """
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (limite,))
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "codigo_informe": r[1],
                    "titulo": r[2],
                    "sede": r[3],
                    "prioridad": r[4],
                    "archivo_generado": r[5],
                    "modelo_ia": r[6],
                    "estado_generacion": r[7],
                    "generado_en": str(r[8]),
                    "existe_en_disco": (SALIDAS_DIR / r[5]).exists(),
                }
                for r in rows
            ]


# Inserta un nuevo registro de generación exitosa en la tabla historial_generacion de PostgreSQL.
def registrar_historial_db(
    informe_id: int,
    nombre_archivo: str,
    modelo_ia: str = MODEL_ID,
    estado_generacion: str = "EXITOSO",
) -> None:
    query = """
        INSERT INTO historial_generacion (informe_id, archivo_generado, modelo_ia, estado_generacion)
        VALUES (%s, %s, %s, %s)
    """
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (informe_id, nombre_archivo, modelo_ia, estado_generacion))
            conn.commit()


# Valida el informe en BD, lee su archivo .txt y genera conclusiones y recomendaciones con la IA.
# ERROR DE CODIGO INEXISTENTE
def _preparar_paquete_informe(
    codigo_informe: str,
    forzar_regenerar: bool = False,
) -> tuple[dict, str, str, str]:
    informe = obtener_informe_db(codigo_informe)
    if not informe:
        raise HTTPException(
            status_code=404,
            detail=f"No existe un informe con el código '{codigo_informe}' en PostgreSQL.",
        )

    try:
        cuerpo = leer_cuerpo_informe(informe["codigo_informe"], TEXTOS_DIR)
    except ErrorLecturaInforme as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.motivo) from exc

    try:
        conclusiones, recomendaciones = generar_conclusiones_y_recomendaciones(
            informe, cuerpo, forzar_regenerar=forzar_regenerar
        )
    except ErrorGeneracionIA as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return informe, cuerpo, conclusiones, recomendaciones


# Endpoint raíz: devuelve mensaje de estado de la API, modelo configurado, ruta de salida y estado de IA.
@app.get("/")
def inicio():
    return {
        "mensaje": "API del Sistema de Generación de Informes con IA (Entregable 2) activa",
        "modelo_ia": MODEL_ID,
        "ruta_salidas": str(SALIDAS_DIR),
        "estado_ia": obtener_estado_ia(),
    }


# Endpoint de diagnóstico: expone el estado actual del motor de IA y la ruta de archivos generados.
@app.get("/estado-ia")
def estado_ia():
    return {
        **obtener_estado_ia(),
        "ruta_salidas": str(SALIDAS_DIR),
    }


# Endpoint GET /informes: retorna el listado de informes desde PostgreSQL o HTTP 500 si falla la BD.
@app.get("/informes")
def listar_informes():
    try:
        return {"informes": listar_informes_db()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error al consultar PostgreSQL: {exc}") from exc


# Endpoint GET /historial: retorna el historial de generaciones desde PostgreSQL o HTTP 500 si falla la BD.
@app.get("/historial")
def listar_historial():
    try:
        return {"historial": listar_historial_db()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error al consultar historial en PostgreSQL: {exc}") from exc


# Endpoint POST /informes/preview: devuelve encabezado, cuerpo, conclusiones y recomendaciones en JSON.
@app.post("/informes/preview")
def previsualizar_informe(payload: SolicitudGeneracion):
    informe, cuerpo, conclusiones, recomendaciones = _preparar_paquete_informe(
        payload.codigo_informe, forzar_regenerar=payload.forzar_regenerar
    )
    return {
        "encabezado": informe,
        "cuerpo": cuerpo,
        "conclusiones": conclusiones,
        "recomendaciones": recomendaciones,
        "modelo_utilizado": "MOCK_RAPIDO" if USE_MOCK_LLM else MODEL_ID,
    }


# Endpoint POST /informes/generar: arma el contexto, renderiza la plantilla .docx, registra historial y descarga el archivo.
@app.post("/informes/generar")
def generar_informe_post(payload: SolicitudGeneracion):
    informe, cuerpo, conclusiones, recomendaciones = _preparar_paquete_informe(
        payload.codigo_informe, forzar_regenerar=payload.forzar_regenerar
    )

    if not PLANTILLA_PATH.exists():
        raise HTTPException(
            status_code=500,
            detail="No se encontró la plantilla 'templates/plantilla_informe.docx'.",
        )

    contexto = {
        "codigo_informe": informe["codigo_informe"],
        "titulo": informe["titulo"],
        "fecha_emision": informe["fecha_emision"],
        "area": informe["area"],
        "solicitante": informe["solicitante"],
        "responsable": informe["responsable"],
        "sede": informe["sede"],
        "prioridad": informe["prioridad"],
        "tipo_informe": informe["tipo_informe"],
        "cuerpo": cuerpo,
        "conclusiones": conclusiones,
        "recomendaciones": recomendaciones,
    }

    nombre_salida = f"{informe['codigo_informe']}.docx"
    ruta_salida = SALIDAS_DIR / nombre_salida
    modelo_usado = "MOCK_RAPIDO" if USE_MOCK_LLM else MODEL_ID
    generar_docx_informe(PLANTILLA_PATH, ruta_salida, contexto)
    registrar_historial_db(informe["id"], nombre_salida, modelo_usado, "EXITOSO")

    return FileResponse(
        path=ruta_salida,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=nombre_salida,
    )


# Atajo GET para generar y descargar un informe por código reutilizando generar_informe_post.
@app.get("/informes/{codigo_informe}/generar")
def generar_informe_get(codigo_informe: str):
    return generar_informe_post(SolicitudGeneracion(codigo_informe=codigo_informe))


# Descarga un archivo .docx ya guardado en outputs/ o responde 404 si aún no existe.
@app.get("/outputs/{nombre_archivo}")
def descargar_archivo_guardado(nombre_archivo: str):
    nombre_seguro = Path(nombre_archivo).name
    ruta = SALIDAS_DIR / nombre_seguro
    if not ruta.exists() or not ruta.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"El archivo '{nombre_seguro}' aún no ha sido generado en '{SALIDAS_DIR}'.",
        )
    return FileResponse(
        path=ruta,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=nombre_seguro,
    )