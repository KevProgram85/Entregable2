# Sistema Completo de Generación de Informes — Entregable 2

Integra **PostgreSQL (`informes_empresa_db`)**, lectura de archivos `.txt` (`UTF-8`), inferencia local con **Qwen/Qwen3-1.7B** (`transformers`), renderizado **docxtpl/Jinja2** a `.docx` y frontend en **React + TypeScript**.

## Estructura
- `sql/02_empresa_real_seed.sql`: Esquema relacional empresarial (`informes` + `historial_generacion`) y carga inicial.
- `data/textos/INF-2026-001.txt` .. `INF-2026-005.txt`: Cuerpos técnicos en UTF-8.
- `templates/plantilla_informe.docx`: Plantilla Word con marcadores Jinja2.
- `backend/`: API FastAPI (`app/main.py`, `app/llm_qwen.py`, `app/reader.py`, `app/doc_generator.py`) y pruebas con `pytest` (`tests/test_api.py`).
- `frontend/`: Interfaz web en React + TypeScript.

## Puesta en marcha
1. **Base de datos PostgreSQL:**
   Asegúrate de tener creada `informes_empresa_db` y ejecuta `sql/02_empresa_real_seed.sql`.
   Verifica `.env`:
   `DATABASE_URL=postgresql://postgres:kevinmago19@localhost:5432/informes_empresa_db`

2. **Backend (FastAPI + Qwen/Qwen3-1.7B):**
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
   *(Para ejecutar pruebas rápidas sin cargar el modelo en memoria: `set USE_MOCK_LLM=true` en Windows PowerShell/CMD y `pytest`.)*

3. **Frontend (React + TypeScript):**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
