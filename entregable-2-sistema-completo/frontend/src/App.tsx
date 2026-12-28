import React, { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

interface EncabezadoInforme {
  codigo_informe: string;
  titulo: string;
  fecha_emision: string;
  area: string;
  solicitante: string;
  responsable: string;
  sede: string;
  prioridad: string;
  tipo_informe: string;
  estado: string;
  total_generaciones?: number;
}

interface PreviewResponse {
  encabezado: EncabezadoInforme;
  cuerpo: string;
  conclusiones: string;
  recomendaciones: string;
  modelo_utilizado?: string;
}

interface HistorialItem {
  id: number;
  codigo_informe: string;
  titulo: string;
  sede: string;
  prioridad: string;
  archivo_generado: string;
  modelo_ia: string;
  estado_generacion: string;
  generado_en: string;
  existe_en_disco?: boolean;
}

interface EstadoIA {
  modo: string;
  modelo_id: string;
  estado: string;
  dispositivo: string;
  detalle: string;
  ruta_salidas?: string;
}

function colorPrioridad(prio: string) {
  const p = prio.toUpperCase();
  if (p === "CRITICA") return { bg: "rgba(244, 63, 94, 0.16)", border: "rgba(244, 63, 94, 0.45)", text: "#fda4af" };
  if (p === "ALTA") return { bg: "rgba(245, 158, 11, 0.16)", border: "rgba(245, 158, 11, 0.45)", text: "#fcd34d" };
  return { bg: "rgba(16, 185, 129, 0.16)", border: "rgba(16, 185, 129, 0.45)", text: "#6ee7b7" };
}

export default function App() {
  const [codigo, setCodigo] = useState("INF-2026-001");
  const [catalogo, setCatalogo] = useState<EncabezadoInforme[]>([]);
  const [historial, setHistorial] = useState<HistorialItem[]>([]);
  const [estadoIA, setEstadoIA] = useState<EstadoIA | null>(null);
  const [backendConectado, setBackendConectado] = useState<boolean>(false);
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [cargando, setCargando] = useState(false);
  const [segundosTranscurridos, setSegundosTranscurridos] = useState(0);
  const [pasoProgreso, setPasoProgreso] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function cargarDatosIniciales() {
    try {
      const [resInf, resHist, resIA] = await Promise.all([
        fetch(`${API_URL}/informes`),
        fetch(`${API_URL}/historial`),
        fetch(`${API_URL}/estado-ia`),
      ]);
      if (resInf.ok) {
        const dataInf = await resInf.json();
        setCatalogo(dataInf.informes || []);
        setBackendConectado(true);
      }
      if (resHist.ok) {
        const dataHist = await resHist.json();
        setHistorial(dataHist.historial || []);
      }
      if (resIA.ok) {
        const dataIA = await resIA.json();
        setEstadoIA(dataIA);
      }
    } catch {
      setBackendConectado(false);
    }
  }

  useEffect(() => {
    cargarDatosIniciales();
    const poll = setInterval(() => {
      fetch(`${API_URL}/estado-ia`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d) {
            setEstadoIA(d);
            setBackendConectado(true);
          }
        })
        .catch(() => setBackendConectado(false));
    }, 5000);
    return () => clearInterval(poll);
  }, []);

  useEffect(() => {
    if (!cargando) {
      setSegundosTranscurridos(0);
      return;
    }
    const timer = setInterval(() => {
      setSegundosTranscurridos((s) => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [cargando]);

  async function manejarVistaPrevia(e: React.FormEvent, forzarRegenerar = false) {
    e.preventDefault();
    setErrorMsg(null);
    setCargando(true);
    setPasoProgreso(
      "Consultando PostgreSQL -> Leyendo archivo .txt -> Ejecutando 2 prompts en Qwen3-1.7B (Conclusiones y Recomendaciones)..."
    );

    try {
      const resp = await fetch(`${API_URL}/informes/preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ codigo_informe: codigo.trim(), forzar_regenerar: forzarRegenerar }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || "No se pudo generar la vista previa.");
      }
      setPreview(data);
      setPasoProgreso(
        `Vista previa generada con ${data.modelo_utilizado || "Qwen/Qwen3-1.7B"} (almacenada en caché para descarga instantánea).`
      );
      await cargarDatosIniciales();
    } catch (err: any) {
      setErrorMsg(err.message || "Error inesperado al conectar con el backend FastAPI.");
      setPasoProgreso("");
    } finally {
      setCargando(false);
    }
  }

  async function manejarDescargarDocx(codigoObjetivo?: string) {
    const cod = (codigoObjetivo || codigo).trim();
    setErrorMsg(null);
    setCargando(true);
    setPasoProgreso(`Generando ${cod}.docx con docxtpl + Jinja2 y guardando en carpeta outputs/...`);

    try {
      const resp = await fetch(`${API_URL}/informes/generar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ codigo_informe: cod }),
      });
      if (!resp.ok) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || "No se pudo generar el documento .docx.");
      }
      const blob = await resp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${cod}.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      setPasoProgreso(`Archivo ${cod}.docx guardado en outputs/${cod}.docx y descargado en tu navegador.`);
      await cargarDatosIniciales();
    } catch (err: any) {
      setErrorMsg(err.message || "Error al descargar el documento.");
      setPasoProgreso("");
    } finally {
      setCargando(false);
    }
  }

  const informeActivo = catalogo.find((c) => c.codigo_informe === codigo.trim());

  return (
    <div style={{ maxWidth: 1120, margin: "0 auto", padding: "2rem 1.25rem 4rem" }}>
      {/* Top Navbar / Hero Header */}
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: 16,
          padding: "22px 26px",
          background: "linear-gradient(135deg, #111827 0%, #16223b 100%)",
          border: "1px solid #263552",
          borderRadius: 16,
          marginBottom: 22,
          boxShadow: "0 12px 32px rgba(0,0,0,0.4)",
        }}
      >
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
            <span
              style={{
                padding: "3px 10px",
                fontSize: 11,
                fontWeight: 700,
                letterSpacing: "0.06em",
                borderRadius: 999,
                background: "rgba(59, 130, 246, 0.18)",
                color: "#93c5fd",
                border: "1px solid rgba(59, 130, 246, 0.4)",
              }}
            >
              ENTREGABLE 2 · PIPELINE IA-NLP
            </span>
            <span className="mono" style={{ fontSize: 12, color: "#64748b" }}>
              PostgreSQL · FastAPI · Qwen3-1.7B · docxtpl
            </span>
          </div>
          <h1 style={{ margin: 0, fontSize: 26, fontWeight: 700, letterSpacing: "-0.02em", color: "#f8fafc" }}>
            Generador Inteligente de Informes Técnicos
          </h1>
          <p style={{ margin: "6px 0 0 0", fontSize: 14, color: "#94a3b8" }}>
            Extracción relacional en <code style={{ color: "#38bdf8" }}>informes_empresa_db</code>, análisis con LLM local y ensamblado Word automático.
          </p>
        </div>

        {/* Live Status Card */}
        <div
          style={{
            background: "#0b1120",
            border: "1px solid #1e293b",
            borderRadius: 12,
            padding: "12px 16px",
            minWidth: 270,
            fontSize: 12.5,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
            <span style={{ color: "#94a3b8", fontWeight: 600 }}>Estado del Backend</span>
            <span
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                fontWeight: 600,
                color: backendConectado ? "#34d399" : "#f87171",
              }}
            >
              <span
                className="pulse-dot"
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: "50%",
                  background: backendConectado ? "#10b981" : "#ef4444",
                }}
              />
              {backendConectado ? "Conectado (8000)" : "Sin conexión"}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 4 }}>
            <span style={{ color: "#94a3b8" }}>Motor IA:</span>
            <span
              className="mono"
              style={{
                color:
                  estadoIA?.estado === "LISTO"
                    ? "#38bdf8"
                    : estadoIA?.estado === "CARGANDO_O_DESCARGANDO"
                    ? "#fbbf24"
                    : "#cbd5e1",
                fontWeight: 600,
              }}
            >
              {estadoIA ? `${estadoIA.modo} (${estadoIA.estado})` : "Verificando..."}
            </span>
          </div>

          {estadoIA?.dispositivo && estadoIA.dispositivo !== "desconocido" && (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ color: "#94a3b8" }}>Dispositivo:</span>
              <span className="mono" style={{ color: "#a7f3d0" }}>
                {estadoIA.dispositivo.toUpperCase()}
              </span>
            </div>
          )}
        </div>
      </header>

      {/* Pipeline Visual Architecture Strip */}
      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
          gap: 12,
          marginBottom: 22,
        }}
      >
        {[
          { step: "PASO 1", title: "PostgreSQL", desc: "Consulta metadatos en informes_empresa_db", color: "#3b82f6" },
          { step: "PASO 2", title: "Lector UTF-8", desc: "Extrae cuerpo técnico de data/textos/*.txt", color: "#06b6d4" },
          { step: "PASO 3", title: "Qwen3-1.7B Local", desc: "2 prompts: Conclusiones + Recomendaciones", color: "#8b5cf6" },
          { step: "PASO 4", title: "Plantilla Jinja2", desc: "Genera outputs/<CODIGO>.docx y descarga", color: "#10b981" },
        ].map((item) => (
          <div
            key={item.step}
            style={{
              background: "#111827",
              border: "1px solid #1f2937",
              borderLeft: `3px solid ${item.color}`,
              borderRadius: 10,
              padding: "12px 14px",
            }}
          >
            <div className="mono" style={{ fontSize: 11, fontWeight: 700, color: item.color }}>
              {item.step} · {item.title}
            </div>
            <div style={{ fontSize: 12.5, color: "#cbd5e1", marginTop: 4 }}>{item.desc}</div>
          </div>
        ))}
      </section>

      {/* Main Control Panel */}
      <section
        style={{
          background: "#111827",
          border: "1px solid #1f2937",
          borderRadius: 14,
          padding: 22,
          marginBottom: 22,
          boxShadow: "0 8px 24px rgba(0,0,0,0.3)",
        }}
      >
        <form onSubmit={(e) => manejarVistaPrevia(e, false)} style={{ display: "flex", gap: 14, flexWrap: "wrap", alignItems: "flex-end" }}>
          <div style={{ flex: "1 1 280px" }}>
            <label htmlFor="codigo-input" style={{ display: "block", fontSize: 13, fontWeight: 600, color: "#cbd5e1", marginBottom: 6 }}>
              Seleccionar o ingresar Código de Informe
            </label>
            <input
              id="codigo-input"
              type="text"
              value={codigo}
              onChange={(e) => setCodigo(e.target.value)}
              placeholder="Ej. INF-2026-001"
              list="lista-codigos"
              className="mono"
              style={{
                width: "100%",
                padding: "11px 14px",
                fontSize: 15,
                borderRadius: 8,
                border: "1px solid #334155",
                background: "#0b1120",
                color: "#f8fafc",
                outline: "none",
              }}
              required
            />
            <datalist id="lista-codigos">
              {catalogo.map((item) => (
                <option key={item.codigo_informe} value={item.codigo_informe}>
                  {item.titulo} ({item.sede})
                </option>
              ))}
            </datalist>
          </div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button
              type="submit"
              disabled={cargando}
              style={{
                padding: "11px 20px",
                fontSize: 14.5,
                fontWeight: 600,
                background: cargando ? "#1e3a8a" : "linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%)",
                color: "#fff",
                border: "1px solid #3b82f6",
                borderRadius: 8,
                cursor: cargando ? "not-allowed" : "pointer",
              }}
            >
              {cargando ? `Procesando IA (${segundosTranscurridos}s)...` : "1. Analizar y Vista Previa IA"}
            </button>

            <button
              type="button"
              onClick={() => manejarDescargarDocx()}
              disabled={cargando}
              style={{
                padding: "11px 20px",
                fontSize: 14.5,
                fontWeight: 600,
                background: cargando ? "#064e3b" : "linear-gradient(135deg, #059669 0%, #047857 100%)",
                color: "#fff",
                border: "1px solid #10b981",
                borderRadius: 8,
                cursor: cargando ? "not-allowed" : "pointer",
              }}
            >
              2. Generar y Descargar .docx
            </button>
          </div>
        </form>

        {/* Quick-select cards for the 5 reports in PostgreSQL */}
        {catalogo.length > 0 && (
          <div style={{ marginTop: 18 }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: "#94a3b8", marginBottom: 8 }}>
              Informes disponibles en PostgreSQL ({catalogo.length} registros):
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
              {catalogo.map((item) => {
                const seleccionado = codigo.trim() === item.codigo_informe;
                const badge = colorPrioridad(item.prioridad);
                return (
                  <button
                    key={item.codigo_informe}
                    type="button"
                    onClick={() => setCodigo(item.codigo_informe)}
                    style={{
                      textAlign: "left",
                      padding: "10px 12px",
                      borderRadius: 10,
                      border: seleccionado ? "1.5px solid #3b82f6" : "1px solid #1f2937",
                      background: seleccionado ? "rgba(37, 99, 235, 0.14)" : "#0b1120",
                      color: "#f1f5f9",
                      cursor: "pointer",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                      <span className="mono" style={{ fontWeight: 700, fontSize: 13, color: "#60a5fa" }}>
                        {item.codigo_informe}
                      </span>
                      <span
                        style={{
                          fontSize: 10.5,
                          fontWeight: 700,
                          padding: "2px 7px",
                          borderRadius: 999,
                          background: badge.bg,
                          border: `1px solid ${badge.border}`,
                          color: badge.text,
                        }}
                      >
                        {item.prioridad}
                      </span>
                    </div>
                    <div style={{ fontSize: 12, color: "#cbd5e1", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                      {item.titulo}
                    </div>
                    <div style={{ fontSize: 11, color: "#64748b", marginTop: 3 }}>{item.sede}</div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Storage location note */}
        <div
          style={{
            marginTop: 16,
            paddingTop: 12,
            borderTop: "1px solid #1f2937",
            display: "flex",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 8,
            fontSize: 12,
            color: "#94a3b8",
          }}
        >
          <span>
            📁 <strong>Carpeta de salida en servidor:</strong>{" "}
            <code style={{ color: "#38bdf8" }}>
              {estadoIA?.ruta_salidas || "entregable-2-sistema-completo/outputs/<CODIGO>.docx"}
            </code>
          </span>
          {informeActivo && (
            <span>
              📄 <strong>Archivo fuente:</strong>{" "}
              <code style={{ color: "#a7f3d0" }}>data/textos/{informeActivo.codigo_informe}.txt</code>
            </span>
          )}
        </div>
      </section>

      {/* Progress / Status Banner */}
      {pasoProgreso && (
        <div
          style={{
            padding: "14px 18px",
            background: cargando ? "rgba(30, 58, 138, 0.35)" : "rgba(6, 78, 59, 0.35)",
            border: `1px solid ${cargando ? "#3b82f6" : "#10b981"}`,
            color: cargando ? "#bfdbfe" : "#a7f3d0",
            borderRadius: 10,
            marginBottom: 20,
            fontSize: 14,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
          }}
        >
          <div>
            {cargando ? "⏳ " : "✅ "}
            {pasoProgreso}
          </div>
          {cargando && (
            <span className="mono" style={{ fontWeight: 700, whiteSpace: "nowrap" }}>
              {segundosTranscurridos}s
            </span>
          )}
        </div>
      )}

      {/* Error Banner */}
      {errorMsg && (
        <div
          style={{
            padding: "14px 18px",
            background: "rgba(127, 29, 29, 0.4)",
            border: "1px solid #f43f5e",
            color: "#fecdd3",
            borderRadius: 10,
            marginBottom: 20,
            fontSize: 14,
          }}
        >
          ❌ {errorMsg}
        </div>
      )}

      {/* Preview Card */}
      {preview && (
        <section
          style={{
            background: "#111827",
            border: "1px solid #263552",
            borderRadius: 14,
            padding: 24,
            marginBottom: 24,
            boxShadow: "0 10px 28px rgba(0,0,0,0.35)",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 12,
              borderBottom: "1px solid #1f2937",
              paddingBottom: 14,
            }}
          >
            <div>
              <span className="mono" style={{ fontSize: 12, fontWeight: 700, color: "#38bdf8", textTransform: "uppercase" }}>
                {preview.encabezado.tipo_informe} · PRIORIDAD {preview.encabezado.prioridad}
              </span>
              <h2 style={{ margin: "4px 0 0 0", fontSize: 20, color: "#f8fafc" }}>{preview.encabezado.titulo}</h2>
            </div>
            <div style={{ textAlign: "right", fontSize: 13.5, color: "#cbd5e1" }}>
              <div>
                <strong>Código:</strong> <span className="mono">{preview.encabezado.codigo_informe}</span>
              </div>
              <div>
                <strong>Fecha:</strong> {preview.encabezado.fecha_emision}
              </div>
            </div>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
              gap: 12,
              marginTop: 14,
              background: "#0b1120",
              border: "1px solid #1e293b",
              padding: 14,
              borderRadius: 10,
              fontSize: 13.5,
              color: "#cbd5e1",
            }}
          >
            <div>
              <strong style={{ color: "#94a3b8" }}>Área:</strong> {preview.encabezado.area}
            </div>
            <div>
              <strong style={{ color: "#94a3b8" }}>Sede:</strong> {preview.encabezado.sede}
            </div>
            <div>
              <strong style={{ color: "#94a3b8" }}>Solicitante:</strong> {preview.encabezado.solicitante}
            </div>
            <div>
              <strong style={{ color: "#94a3b8" }}>Responsable:</strong> {preview.encabezado.responsable}
            </div>
          </div>

          <div style={{ marginTop: 18 }}>
            <h3 style={{ margin: "0 0 8px 0", fontSize: 15, color: "#e2e8f0" }}>
              Cuerpo Técnico Leído (<code style={{ color: "#38bdf8" }}>{preview.encabezado.codigo_informe}.txt</code>)
            </h3>
            <div
              style={{
                background: "#0b1120",
                border: "1px solid #1e293b",
                borderRadius: 10,
                padding: 14,
                whiteSpace: "pre-line",
                lineHeight: 1.65,
                fontSize: 14,
                color: "#cbd5e1",
              }}
            >
              {preview.cuerpo}
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: 16, marginTop: 18 }}>
            <div
              style={{
                padding: 16,
                background: "rgba(6, 78, 59, 0.22)",
                borderRadius: 10,
                border: "1px solid rgba(16, 185, 129, 0.4)",
              }}
            >
              <h3 style={{ margin: "0 0 8px 0", fontSize: 15, color: "#34d399" }}>
                Conclusiones Generadas ({preview.modelo_utilizado || "Qwen3-1.7B"})
              </h3>
              <p style={{ whiteSpace: "pre-line", lineHeight: 1.65, margin: 0, fontSize: 14, color: "#ecfdf5" }}>
                {preview.conclusiones}
              </p>
            </div>

            <div
              style={{
                padding: 16,
                background: "rgba(30, 58, 138, 0.25)",
                borderRadius: 10,
                border: "1px solid rgba(59, 130, 246, 0.45)",
              }}
            >
              <h3 style={{ margin: "0 0 8px 0", fontSize: 15, color: "#60a5fa" }}>
                Recomendaciones Generadas ({preview.modelo_utilizado || "Qwen3-1.7B"})
              </h3>
              <p style={{ whiteSpace: "pre-line", lineHeight: 1.65, margin: 0, fontSize: 14, color: "#eff6ff" }}>
                {preview.recomendaciones}
              </p>
            </div>
          </div>
        </section>
      )}

      {/* History Table with Direct Download Links */}
      {historial.length > 0 && (
        <section
          style={{
            background: "#111827",
            border: "1px solid #1f2937",
            borderRadius: 14,
            padding: 22,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 8 }}>
            <h3 style={{ margin: 0, fontSize: 17, color: "#f8fafc" }}>
              Historial de Generaciones en PostgreSQL (<code style={{ color: "#38bdf8" }}>historial_generacion</code>)
            </h3>
            <span style={{ fontSize: 12, color: "#94a3b8" }}>
              Descarga directa desde <code>outputs/</code> o regeneración bajo demanda
            </span>
          </div>

          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5 }}>
              <thead>
                <tr style={{ background: "#0b1120", textAlign: "left", color: "#94a3b8" }}>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937" }}>Código</th>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937" }}>Sede</th>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937" }}>Archivo</th>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937" }}>Modelo IA</th>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937" }}>Fecha</th>
                  <th style={{ padding: "10px 12px", borderBottom: "1px solid #1f2937", textAlign: "right" }}>Acción</th>
                </tr>
              </thead>
              <tbody>
                {historial.map((h) => (
                  <tr key={h.id} style={{ borderBottom: "1px solid #1f2937" }}>
                    <td className="mono" style={{ padding: "10px 12px", fontWeight: 700, color: "#60a5fa" }}>
                      {h.codigo_informe}
                    </td>
                    <td style={{ padding: "10px 12px", color: "#cbd5e1" }}>{h.sede}</td>
                    <td className="mono" style={{ padding: "10px 12px", color: "#e2e8f0" }}>
                      {h.archivo_generado}
                    </td>
                    <td className="mono" style={{ padding: "10px 12px", color: "#a7f3d0", fontSize: 12.5 }}>
                      {h.modelo_ia}
                    </td>
                    <td style={{ padding: "10px 12px", color: "#94a3b8", fontSize: 12.5 }}>{h.generado_en}</td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>
                      {h.existe_en_disco ? (
                        <a
                          href={`${API_URL}/outputs/${encodeURIComponent(h.archivo_generado)}`}
                          download={h.archivo_generado}
                          style={{
                            display: "inline-block",
                            padding: "5px 11px",
                            fontSize: 12,
                            fontWeight: 600,
                            borderRadius: 6,
                            background: "rgba(16, 185, 129, 0.18)",
                            border: "1px solid rgba(16, 185, 129, 0.45)",
                            color: "#6ee7b7",
                            textDecoration: "none",
                          }}
                        >
                          ⬇ Descargar .docx
                        </a>
                      ) : (
                        <button
                          type="button"
                          onClick={() => manejarDescargarDocx(h.codigo_informe)}
                          disabled={cargando}
                          style={{
                            padding: "5px 11px",
                            fontSize: 12,
                            fontWeight: 600,
                            borderRadius: 6,
                            background: "rgba(59, 130, 246, 0.18)",
                            border: "1px solid rgba(59, 130, 246, 0.45)",
                            color: "#93c5fd",
                            cursor: "pointer",
                          }}
                        >
                          Generar .docx
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
