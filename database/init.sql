-- ============================================================================
-- SISTEMA DE MONITOREO DE CONTAMINACION DEL AIRE (AtmosMap)
-- Esquema Base de Datos PostgreSQL 16 + PostGIS
-- Responsable: Ryoko (DB, Seguridad e Ingesta de Datos)
-- Sincronizado 1:1 con database/DB.md
-- ============================================================================

-- 1. Extensiones requeridas
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================================================================
-- 2. SEGURIDAD, ROLES Y USUARIOS (RF-10)
-- ============================================================================

CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(50) UNIQUE NOT NULL CHECK (
        nombre IN ('administrador', 'tecnico_ambiental', 'analista_ambiental', 'usuario_consulta')
    ),
    descripcion TEXT NOT NULL,
    permisos JSONB NOT NULL DEFAULT '{}'::jsonb,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS usuarios (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nombre_completo VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    rol_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- 3. INFORMACION GEOGRAFICA Y MODELOS 3D DEM (RF-01, RF-02)
-- ============================================================================

CREATE TABLE IF NOT EXISTS zonas_estudio (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nombre VARCHAR(150) NOT NULL,
    descripcion TEXT,
    poligono GEOMETRY(Polygon, 4326) NOT NULL,
    area_km2 NUMERIC(12, 4),
    elevacion_min_msnm NUMERIC(8, 2),
    elevacion_max_msnm NUMERIC(8, 2),
    creado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS puntos_geograficos (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zona_id UUID REFERENCES zonas_estudio(id) ON DELETE SET NULL,
    nombre VARCHAR(120) NOT NULL,
    descripcion TEXT,
    latitud NUMERIC(10, 7) NOT NULL CHECK (latitud BETWEEN -90 AND 90),
    longitud NUMERIC(10, 7) NOT NULL CHECK (longitud BETWEEN -180 AND 180),
    elevacion_msnm NUMERIC(8, 2) NOT NULL CHECK (elevacion_msnm BETWEEN -500 AND 9000),
    geom GEOGRAPHY(PointZ, 4326) NOT NULL,
    origen_dato VARCHAR(20) NOT NULL DEFAULT 'manual' CHECK (
        origen_dato IN ('manual', 'csv', 'excel', 'geojson')
    ),
    creado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS modelos_dem (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zona_id UUID REFERENCES zonas_estudio(id) ON DELETE SET NULL,
    nombre VARCHAR(150) NOT NULL,
    ruta_archivo TEXT NOT NULL,
    ruta_heightmap_png TEXT NOT NULL,
    ruta_textura_png TEXT,
    formato VARCHAR(20) NOT NULL DEFAULT 'GeoTIFF' CHECK (formato IN ('GeoTIFF', 'ASCII_GRID')),
    resolucion_metros NUMERIC(8, 2),
    elevacion_min_msnm NUMERIC(8, 2),
    elevacion_max_msnm NUMERIC(8, 2),
    bbox_oeste NUMERIC(10, 7) NOT NULL CHECK (bbox_oeste BETWEEN -180 AND 180),
    bbox_sur NUMERIC(10, 7) NOT NULL CHECK (bbox_sur BETWEEN -90 AND 90),
    bbox_este NUMERIC(10, 7) NOT NULL CHECK (bbox_este BETWEEN -180 AND 180),
    bbox_norte NUMERIC(10, 7) NOT NULL CHECK (bbox_norte BETWEEN -90 AND 90),
    bbox GEOMETRY(Polygon, 4326),
    subido_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- 4. ESTACIONES DE MONITOREO (RF-03)
-- ============================================================================

CREATE TABLE IF NOT EXISTS estaciones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo VARCHAR(30) UNIQUE NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    descripcion TEXT,
    ubicacion_texto VARCHAR(255),
    latitud NUMERIC(10, 7) NOT NULL CHECK (latitud BETWEEN -90 AND 90),
    longitud NUMERIC(10, 7) NOT NULL CHECK (longitud BETWEEN -180 AND 180),
    elevacion_msnm NUMERIC(8, 2) NOT NULL CHECK (elevacion_msnm BETWEEN -500 AND 9000),
    geom GEOGRAPHY(PointZ, 4326) NOT NULL,
    zona_id UUID REFERENCES zonas_estudio(id) ON DELETE SET NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS historial_estaciones (
    id BIGSERIAL PRIMARY KEY,
    estacion_id UUID NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE,
    accion VARCHAR(30) NOT NULL CHECK (
        accion IN ('CREACION', 'EDICION', 'ACTIVACION', 'DESACTIVACION', 'MANTENIMIENTO')
    ),
    detalle TEXT,
    usuario_id UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- 5. MEDICIONES DE CONTAMINANTES Y METEOROLOGIA (RF-04, RF-05)
-- Precision estricta NUMERIC(12, 6) segun AGENTS.md
-- ============================================================================

CREATE TABLE IF NOT EXISTS mediciones_contaminantes (
    id BIGSERIAL PRIMARY KEY,
    estacion_id UUID NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE,
    fecha_hora TIMESTAMPTZ NOT NULL,
    contaminante VARCHAR(20) NOT NULL CHECK (
        contaminante IN ('PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3')
    ),
    valor NUMERIC(12, 6) NOT NULL CHECK (valor >= 0),
    unidad VARCHAR(15) NOT NULL CHECK (unidad IN ('ug/m3', 'ppm')),
    origen_dato VARCHAR(20) NOT NULL DEFAULT 'manual' CHECK (
        origen_dato IN ('manual', 'csv', 'excel')
    ),
    registrado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_medicion_cont_est_fecha_tipo UNIQUE (estacion_id, fecha_hora, contaminante)
);

CREATE TABLE IF NOT EXISTS mediciones_meteorologicas (
    id BIGSERIAL PRIMARY KEY,
    estacion_id UUID NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE,
    fecha_hora TIMESTAMPTZ NOT NULL,
    temperatura_c NUMERIC(12, 6) CHECK (temperatura_c BETWEEN -60 AND 65),
    velocidad_viento NUMERIC(12, 6) CHECK (velocidad_viento >= 0 AND velocidad_viento <= 200),
    unidad_viento VARCHAR(10) NOT NULL DEFAULT 'm/s' CHECK (unidad_viento IN ('m/s', 'km/h')),
    direccion_viento_grados NUMERIC(12, 6) CHECK (direccion_viento_grados BETWEEN 0 AND 360),
    direccion_cardinal VARCHAR(5),
    registrado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_medicion_met_est_fecha UNIQUE (estacion_id, fecha_hora)
);

-- ============================================================================
-- 6. UMBRALES CONFIGURABLES Y AUDITORIA DE REPORTES (RF-04.10, RF-07, RF-09)
-- ============================================================================

CREATE TABLE IF NOT EXISTS umbrales_configuracion (
    id SERIAL PRIMARY KEY,
    contaminante VARCHAR(20) UNIQUE NOT NULL CHECK (
        contaminante IN ('PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3')
    ),
    unidad VARCHAR(15) NOT NULL CHECK (unidad IN ('ug/m3', 'ppm')),
    rango_min_valido NUMERIC(12, 6) NOT NULL DEFAULT 0,
    rango_max_valido NUMERIC(12, 6) NOT NULL,
    nivel_moderado NUMERIC(12, 6) NOT NULL,
    nivel_alto NUMERIC(12, 6) NOT NULL,
    nivel_critico NUMERIC(12, 6) NOT NULL,
    actualizado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_umbrales_orden CHECK (
        rango_min_valido <= nivel_moderado
        AND nivel_moderado < nivel_alto
        AND nivel_alto < nivel_critico
        AND nivel_critico <= rango_max_valido
    )
);

CREATE TABLE IF NOT EXISTS reportes_generados (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    titulo VARCHAR(200) NOT NULL,
    tipo_reporte VARCHAR(40) NOT NULL CHECK (
        tipo_reporte IN ('POR_CONTAMINANTE', 'POR_ESTACION', 'ZONAS_CRITICAS')
    ),
    contaminante VARCHAR(20) CHECK (
        contaminante IN ('PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3')
    ),
    estacion_id UUID REFERENCES estaciones(id) ON DELETE SET NULL,
    parametros_filtro JSONB NOT NULL DEFAULT '{}'::jsonb,
    generado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- 7. INDICES ESPACIALES Y DE RENDIMIENTO
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_zonas_estudio_poligono ON zonas_estudio USING GIST (poligono);
CREATE INDEX IF NOT EXISTS idx_puntos_geo_geom ON puntos_geograficos USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_modelos_dem_bbox ON modelos_dem USING GIST (bbox);
CREATE INDEX IF NOT EXISTS idx_estaciones_geom ON estaciones USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_estaciones_activa ON estaciones (activa);
CREATE INDEX IF NOT EXISTS idx_historial_estacion_fecha ON historial_estaciones (estacion_id, fecha_hora DESC);
CREATE INDEX IF NOT EXISTS idx_mediciones_cont_estacion_fecha ON mediciones_contaminantes (estacion_id, fecha_hora DESC);
CREATE INDEX IF NOT EXISTS idx_mediciones_cont_tipo_fecha ON mediciones_contaminantes (contaminante, fecha_hora DESC);
CREATE INDEX IF NOT EXISTS idx_mediciones_met_estacion_fecha ON mediciones_meteorologicas (estacion_id, fecha_hora DESC);

-- ============================================================================
-- 8. TRIGGERS AUTOMATICOS (PostGIS, Areas y Timestamps)
-- ============================================================================

CREATE OR REPLACE FUNCTION fn_sync_pointz_geography()
RETURNS TRIGGER AS $$
BEGIN
    NEW.geom := ST_SetSRID(
        ST_MakePoint(
            NEW.longitud::double precision,
            NEW.latitud::double precision,
            NEW.elevacion_msnm::double precision
        ),
        4326
    )::geography;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_sync_estacion_geom_y_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.geom := ST_SetSRID(
        ST_MakePoint(
            NEW.longitud::double precision,
            NEW.latitud::double precision,
            NEW.elevacion_msnm::double precision
        ),
        4326
    )::geography;
    NEW.actualizado_en := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_sync_zona_estudio()
RETURNS TRIGGER AS $$
BEGIN
    IF NOT ST_IsValid(NEW.poligono) THEN
        RAISE EXCEPTION 'El poligono de la zona de estudio no es geometricamente valido.';
    END IF;
    NEW.area_km2 := ROUND((ST_Area(NEW.poligono::geography) / 1000000.0)::numeric, 4);
    NEW.actualizado_en := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_set_actualizado_en()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_estacion_geom ON estaciones;
CREATE TRIGGER trg_sync_estacion_geom
BEFORE INSERT OR UPDATE OF latitud, longitud, elevacion_msnm ON estaciones
FOR EACH ROW
EXECUTE FUNCTION fn_sync_estacion_geom_y_timestamp();

DROP TRIGGER IF EXISTS trg_sync_punto_geo_geom ON puntos_geograficos;
CREATE TRIGGER trg_sync_punto_geo_geom
BEFORE INSERT OR UPDATE OF latitud, longitud, elevacion_msnm ON puntos_geograficos
FOR EACH ROW
EXECUTE FUNCTION fn_sync_pointz_geography();

DROP TRIGGER IF EXISTS trg_sync_zona_estudio ON zonas_estudio;
CREATE TRIGGER trg_sync_zona_estudio
BEFORE INSERT OR UPDATE OF poligono ON zonas_estudio
FOR EACH ROW
EXECUTE FUNCTION fn_sync_zona_estudio();

DROP TRIGGER IF EXISTS trg_usuarios_actualizado ON usuarios;
CREATE TRIGGER trg_usuarios_actualizado
BEFORE UPDATE ON usuarios
FOR EACH ROW
EXECUTE FUNCTION fn_set_actualizado_en();

DROP TRIGGER IF EXISTS trg_mediciones_cont_actualizado ON mediciones_contaminantes;
CREATE TRIGGER trg_mediciones_cont_actualizado
BEFORE UPDATE ON mediciones_contaminantes
FOR EACH ROW
EXECUTE FUNCTION fn_set_actualizado_en();

DROP TRIGGER IF EXISTS trg_mediciones_met_actualizado ON mediciones_meteorologicas;
CREATE TRIGGER trg_mediciones_met_actualizado
BEFORE UPDATE ON mediciones_meteorologicas
FOR EACH ROW
EXECUTE FUNCTION fn_set_actualizado_en();

DROP TRIGGER IF EXISTS trg_umbrales_actualizado ON umbrales_configuracion;
CREATE TRIGGER trg_umbrales_actualizado
BEFORE UPDATE ON umbrales_configuracion
FOR EACH ROW
EXECUTE FUNCTION fn_set_actualizado_en();
