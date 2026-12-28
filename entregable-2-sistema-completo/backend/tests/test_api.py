from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app import main as main_module
from app.reader import ErrorLecturaInforme, leer_cuerpo_informe


def test_leer_cuerpo_valido(tmp_path: Path):
    archivo = tmp_path / "INF-2026-001.txt"
    archivo.write_text("Texto de prueba válido en UTF-8.", encoding="utf-8")
    assert leer_cuerpo_informe("INF-2026-001", tmp_path) == "Texto de prueba válido en UTF-8."


def test_leer_cuerpo_inexistente(tmp_path: Path):
    with pytest.raises(ErrorLecturaInforme) as exc:
        leer_cuerpo_informe("INF-9999-999", tmp_path)
    assert exc.value.status_code == 404


def test_leer_cuerpo_vacio(tmp_path: Path):
    archivo = tmp_path / "INF-2026-002.txt"
    archivo.write_text("   \n\t  ", encoding="utf-8")
    with pytest.raises(ErrorLecturaInforme) as exc:
        leer_cuerpo_informe("INF-2026-002", tmp_path)
    assert exc.value.status_code == 422


def test_endpoints_preview_y_generar_con_mocks(monkeypatch, tmp_path: Path):
    txt_dir = tmp_path / "textos"
    txt_dir.mkdir()
    (txt_dir / "INF-2026-001.txt").write_text(
        "Se evaluaron los servidores del centro de cómputo sin interrupciones críticas.",
        encoding="utf-8",
    )

    monkeypatch.setattr(main_module, "TEXTOS_DIR", txt_dir)
    monkeypatch.setattr(main_module, "SALIDAS_DIR", tmp_path / "outputs")
    monkeypatch.setattr(
        main_module,
        "obtener_informe_db",
        lambda codigo: {
            "id": 1,
            "codigo_informe": "INF-2026-001",
            "titulo": "Diagnóstico de disponibilidad y carga de servidores",
            "fecha_emision": "2026-11-10",
            "area": "Infraestructura y Redes",
            "solicitante": "Gerencia de Operaciones",
            "responsable": "Kevin Gutiérrez",
            "sede": "Sede Central - Puno",
            "prioridad": "ALTA",
            "tipo_informe": "DIAGNOSTICO_INFRAESTRUCTURA",
            "estado": "ACTIVO",
        }
        if codigo == "INF-2026-001"
        else None,
    )
    monkeypatch.setattr(
        main_module,
        "generar_conclusiones_y_recomendaciones",
        lambda meta, cuerpo: (
            "Conclusión generada en prueba unitaria.",
            "Recomendación generada en prueba unitaria.",
        ),
    )
    monkeypatch.setattr(main_module, "registrar_historial_db", lambda *args, **kwargs: None)

    client = TestClient(main_module.app)

    resp_404 = client.post("/informes/generar", json={"codigo_informe": "NO-EXISTE"})
    assert resp_404.status_code == 404

    resp_prev = client.post("/informes/preview", json={"codigo_informe": "INF-2026-001"})
    assert resp_prev.status_code == 200
    body = resp_prev.json()
    assert body["encabezado"]["sede"] == "Sede Central - Puno"
    assert "Conclusión" in body["conclusiones"]

    resp_ok = client.post("/informes/generar", json={"codigo_informe": "INF-2026-001"})
    assert resp_ok.status_code == 200
    assert resp_ok.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
