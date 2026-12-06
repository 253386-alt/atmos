-- ============================================================================
-- SISTEMA DE MONITOREO DE CONTAMINACION DEL AIRE (AtmosMap)
-- Datos de Demostracion Idempotentes (Estaciones, Mediciones y Meteorologia)
-- Responsable: Ryoko
--
-- Este script es OPCIONAL y esta pensado para demos y pruebas locales.
-- Se ejecuta despues de init.sql y seed.sql. Es idempotente: puede correrse
-- varias veces sin duplicar filas.
--
-- Los codigos EST-01, EST-02 y EST-03 coinciden con
-- database/sample_data/mediciones_ejemplo.csv, de modo que la importacion
-- masiva del CSV funciona sobre una base recien sembrada.
-- ============================================================================

-- 1. Estaciones de demostracion (area metropolitana de la Ciudad de Mexico)
INSERT INTO estaciones (
    codigo,
    nombre,
    descripcion,
    ubicacion_texto,
    latitud,
    longitud,
    elevacion_msnm,
    activa,
    creado_por
)
VALUES
(
    'EST-01',
    'Estacion Centro Historico',
    'Estacion urbana de referencia para la demostracion.',
    'Centro Historico, Ciudad de Mexico',
    19.4326080,
    -99.1332090,
    2240.00,
    TRUE,
    (SELECT id FROM usuarios WHERE email = 'admin@atmosmap.org')
),
(
    'EST-02',
    'Estacion Coyoacan',
    'Estacion residencial-universitaria para la demostracion.',
    'Coyoacan, Ciudad de Mexico',
    19.3467000,
    -99.1618000,
    2250.00,
    TRUE,
    (SELECT id FROM usuarios WHERE email = 'admin@atmosmap.org')
),
(
    'EST-03',
    'Estacion Azcapotzalco',
    'Estacion industrial para la demostracion.',
    'Azcapotzalco, Ciudad de Mexico',
    19.4841000,
    -99.1845000,
    2245.00,
    TRUE,
    (SELECT id FROM usuarios WHERE email = 'admin@atmosmap.org')
)
ON CONFLICT (codigo) DO NOTHING;

-- 2. Mediciones de contaminantes (coinciden con mediciones_ejemplo.csv)
INSERT INTO mediciones_contaminantes (
    estacion_id,
    fecha_hora,
    contaminante,
    valor,
    unidad,
    origen_dato,
    registrado_por
)
SELECT
    e.id,
    m.fecha_hora,
    m.contaminante,
    m.valor,
    m.unidad,
    'csv',
    (SELECT id FROM usuarios WHERE email = 'admin@atmosmap.org')
FROM estaciones e
JOIN (
    VALUES
        ('EST-01', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM2.5', 24.50, 'ug/m3'),
        ('EST-01', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM10',  68.20, 'ug/m3'),
        ('EST-01', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'NO2',   42.10, 'ug/m3'),
        ('EST-01', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'O3',   115.00, 'ug/m3'),
        ('EST-02', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM2.5', 41.80, 'ug/m3'),
        ('EST-02', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM10', 112.40, 'ug/m3'),
        ('EST-02', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'SO2',   52.30, 'ug/m3'),
        ('EST-02', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'CO',     3.20, 'ppm'),
        ('EST-03', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM2.5', 63.10, 'ug/m3'),
        ('EST-03', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'PM10', 164.00, 'ug/m3'),
        ('EST-03', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'NO2',  108.50, 'ug/m3'),
        ('EST-03', TIMESTAMPTZ '2026-12-01T12:00:00Z', 'CO',     5.80, 'ppm')
) AS m(codigo, fecha_hora, contaminante, valor, unidad)
    ON m.codigo = e.codigo
ON CONFLICT ON CONSTRAINT uq_medicion_cont_est_fecha_tipo DO NOTHING;

-- 3. Variables meteorologicas de ejemplo (una lectura por estacion)
INSERT INTO mediciones_meteorologicas (
    estacion_id,
    fecha_hora,
    temperatura_c,
    velocidad_viento,
    unidad_viento,
    direccion_viento_grados,
    direccion_cardinal,
    registrado_por
)
SELECT
    e.id,
    m.fecha_hora,
    m.temperatura_c,
    m.velocidad_viento,
    m.unidad_viento,
    m.direccion_viento_grados,
    m.direccion_cardinal,
    (SELECT id FROM usuarios WHERE email = 'admin@atmosmap.org')
FROM estaciones e
JOIN (
    VALUES
        ('EST-01', TIMESTAMPTZ '2026-12-01T12:00:00Z', 21.50, 3.40, 'm/s',  45.00, 'NE'),
        ('EST-02', TIMESTAMPTZ '2026-12-01T12:00:00Z', 20.80, 2.10, 'm/s', 180.00, 'S'),
        ('EST-03', TIMESTAMPTZ '2026-12-01T12:00:00Z', 22.30, 4.70, 'm/s', 270.00, 'O')
) AS m(codigo, fecha_hora, temperatura_c, velocidad_viento, unidad_viento, direccion_viento_grados, direccion_cardinal)
    ON m.codigo = e.codigo
ON CONFLICT ON CONSTRAINT uq_medicion_met_est_fecha DO NOTHING;
