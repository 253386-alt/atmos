-- ============================================================================
-- SISTEMA DE MONITOREO DE CONTAMINACION DEL AIRE (AtmosMap)
-- Datos Semilla Idempotentes (Roles, Usuario Admin Inicial y Umbrales)
-- Responsable: Ryoko
-- ============================================================================

-- 1. Roles base del sistema (snake_case estricto segun AGENTS.md)
INSERT INTO roles (nombre, descripcion, permisos) VALUES
(
    'administrador',
    'Gestiona usuarios, estaciones, umbrales configurables y configuracion general.',
    '{"all": true}'::jsonb
),
(
    'tecnico_ambiental',
    'Registra estaciones, datos de monitoreo de contaminantes y variables meteorologicas.',
    '{"estaciones": ["read", "create", "update"], "mediciones": ["read", "create", "update", "import"]}'::jsonb
),
(
    'analista_ambiental',
    'Delimita zonas geograficas, carga DEM, ejecuta interpolaciones IDW/Kriging y genera reportes.',
    '{"geografia": ["read", "create", "update", "delete"], "dem": ["read", "create"], "mapas": ["read", "interpolate"], "analitica": ["read"], "reportes": ["read", "create"]}'::jsonb
),
(
    'usuario_consulta',
    'Visualiza mapas 2D/3D, indicadores de zonas criticas y descarga reportes.',
    '{"estaciones": ["read"], "geografia": ["read"], "dem": ["read"], "mapas": ["read"], "analitica": ["read"], "reportes": ["read"]}'::jsonb
)
ON CONFLICT (nombre) DO NOTHING;

-- 2. Usuario administrador inicial (Credenciales dev: admin@atmosmap.local / AdminAtmos2026!)
-- IMPORTANTE: Cambiar contraseña tras el primer despliegue en AWS RDS.
INSERT INTO usuarios (nombre_completo, email, password_hash, rol_id, activo)
SELECT
    'Administrador AtmosMap',
    'admin@atmosmap.local',
    crypt('AdminAtmos2026!', gen_salt('bf', 10)),
    r.id,
    TRUE
FROM roles r
WHERE r.nombre = 'administrador'
ON CONFLICT (email) DO NOTHING;

-- 3. Umbrales iniciales de referencia para los 6 contaminantes (EPA / OMS)
INSERT INTO umbrales_configuracion (
    contaminante,
    unidad,
    rango_min_valido,
    rango_max_valido,
    nivel_moderado,
    nivel_alto,
    nivel_critico
) VALUES
('PM2.5', 'ug/m3', 0.000000, 1000.000000, 12.000000, 35.500000, 55.500000),
('PM10',  'ug/m3', 0.000000, 2000.000000, 54.000000, 155.000000, 255.000000),
('NO2',   'ug/m3', 0.000000, 2000.000000, 40.000000, 100.000000, 200.000000),
('SO2',   'ug/m3', 0.000000, 2000.000000, 40.000000, 125.000000, 350.000000),
('CO',    'ppm',   0.000000, 100.000000,  4.500000,   9.500000,  15.500000),
('O3',    'ug/m3', 0.000000, 1000.000000, 100.000000, 160.000000, 240.000000)
ON CONFLICT (contaminante) DO NOTHING;
