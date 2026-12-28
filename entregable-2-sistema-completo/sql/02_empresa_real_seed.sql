-- Script de inicialización y carga de datos empresariales simulados (informes_empresa_db)
DROP TABLE IF EXISTS historial_generacion;
DROP TABLE IF EXISTS informes;

CREATE TABLE informes (
    id SERIAL PRIMARY KEY,
    codigo_informe VARCHAR(30) NOT NULL UNIQUE,
    titulo VARCHAR(200) NOT NULL,
    fecha_emision DATE NOT NULL,
    area VARCHAR(100) NOT NULL,
    solicitante VARCHAR(120) NOT NULL,
    responsable VARCHAR(120) NOT NULL,
    sede VARCHAR(100) NOT NULL DEFAULT 'Sede Central - Puno',
    prioridad VARCHAR(20) NOT NULL DEFAULT 'MEDIA',
    tipo_informe VARCHAR(60) NOT NULL DEFAULT 'TECNICO_OPERATIVO',
    estado VARCHAR(30) NOT NULL DEFAULT 'ACTIVO',
    creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE historial_generacion (
    id SERIAL PRIMARY KEY,
    informe_id INTEGER NOT NULL REFERENCES informes(id) ON DELETE CASCADE,
    generado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archivo_generado VARCHAR(255) NOT NULL,
    modelo_ia VARCHAR(80) NOT NULL DEFAULT 'Qwen/Qwen3-1.7B',
    estado_generacion VARCHAR(30) NOT NULL DEFAULT 'EXITOSO'
);

INSERT INTO informes (
    codigo_informe, titulo, fecha_emision, area, solicitante, responsable,
    sede, prioridad, tipo_informe, estado
) VALUES
(
    'INF-2026-001',
    'Diagnóstico de disponibilidad y carga de servidores en centro de cómputo',
    '2026-11-10',
    'Infraestructura y Redes',
    'Gerencia de Operaciones',
    'Kevin Gutiérrez',
    'Sede Central - Puno',
    'ALTA',
    'DIAGNOSTICO_INFRAESTRUCTURA',
    'ACTIVO'
),
(
    'INF-2026-002',
    'Auditoría de tiempos de atención y escalamiento en mesa de ayuda TI',
    '2026-11-12',
    'Soporte TI y Service Desk',
    'Dirección Administrativa',
    'Renso Choquepata',
    'Sede Central - Puno',
    'MEDIA',
    'CONTROL_SLA',
    'ACTIVO'
),
(
    'INF-2026-003',
    'Inventario físico, vida útil y baja técnica de estaciones de trabajo y periféricos',
    '2026-11-15',
    'Logística y Soporte Técnico',
    'Jefatura de Operaciones de Planta',
    'Edward Mamani',
    'Sucursal Juliaca',
    'MEDIA',
    'AUDITORIA_ACTIVOS',
    'ACTIVO'
),
(
    'INF-2026-004',
    'Verificación de respaldos críticos, RPO/RTO y pruebas de restauración ante incidentes',
    '2026-11-18',
    'Seguridad de la Información y Continuidad',
    'Subgerencia de Sistemas y Riesgos',
    'Roger Mamani',
    'Sede Central - Puno',
    'CRITICA',
    'CONTINUIDAD_NEGOCIO',
    'ACTIVO'
),
(
    'INF-2026-005',
    'Evaluación de estabilidad de enlaces WAN/LAN y latencia en red corporativa',
    '2026-11-20',
    'Redes y Comunicaciones',
    'Gerencia de Operaciones',
    'Kevin Gutiérrez',
    'Sucursal Juliaca',
    'ALTA',
    'RED_COMUNICACIONES',
    'ACTIVO'
);

INSERT INTO historial_generacion (informe_id, archivo_generado, modelo_ia, estado_generacion) VALUES
(1, 'INF-2026-001.docx', 'SIN_IA_ENTREGABLE_1', 'EXITOSO'),
(1, 'INF-2026-001.docx', 'Qwen/Qwen3-1.7B', 'EXITOSO'),
(2, 'INF-2026-002.docx', 'Qwen/Qwen3-1.7B', 'EXITOSO'),
(4, 'INF-2026-004.docx', 'Qwen/Qwen3-1.7B', 'EXITOSO');
