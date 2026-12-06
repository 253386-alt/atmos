# DB.md — Arquitectura de Base de Datos (PostgreSQL 16 + PostGIS)

**Responsable:** Ryoko  
**Requerimientos cubiertos:** `RF-01` (almacenamiento espacial), `RF-02` (metadatos DEM), `RF-03`, `RF-04`, `RF-05`, `RF-07` (umbrales), `RF-09` (auditoría reportes), `RF-10`  
**Servicio de Despliegue:** AWS RDS (PostgreSQL 16 con extensión PostGIS)

> **Fuente única de verdad:** Este documento está sincronizado 1:1 con [init.sql](init.sql) y [seed.sql](seed.sql). Cualquier cambio de columna o restricción debe reflejarse en ambos archivos y en `backend/app/models/`.

---

## 1. Extensiones Requeridas
El script `database/init.sql` habilita antes de crear tablas:
```sql
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
```
> Se utiliza `gen_random_uuid()` nativo de PostgreSQL 16 para llaves primarias `UUID`, y `pgcrypto` (`crypt`, `gen_salt('bf', 10)`) para el hash bcrypt del usuario administrador inicial en `seed.sql`.

---

## 2. Esquema Relacional y Geoespacial

### 2.1 Seguridad, Roles y Usuarios (`RF-10`)
- **`roles`**:
  - `id` (`SERIAL PRIMARY KEY`)
  - `nombre` (`VARCHAR(50) UNIQUE NOT NULL`): exactamente `'administrador'`, `'tecnico_ambiental'`, `'analista_ambiental'`, `'usuario_consulta'`.
  - `descripcion` (`TEXT NOT NULL`)
  - `permisos` (`JSONB NOT NULL DEFAULT '{}'::jsonb`)
  - `creado_en` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
- **`usuarios`**:
  - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
  - `nombre_completo` (`VARCHAR(150) NOT NULL`)
  - `email` (`VARCHAR(150) UNIQUE NOT NULL`)
  - `password_hash` (`TEXT NOT NULL`)
  - `rol_id` (`INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT`)
  - `activo` (`BOOLEAN NOT NULL DEFAULT TRUE`)
  - `creado_en`, `actualizado_en` (`TIMESTAMPTZ`)

### 2.2 Información Geográfica y Modelos DEM (`RF-01`, `RF-02`)
- **`zonas_estudio`** (`RF-01.5`, `RF-01.6`):
  - Almacena polígonos en `GEOMETRY(Polygon, 4326)` (índice `GIST`) para soportar validación `ST_IsValid`, recorte espacial y exportación GeoJSON; un trigger calcula automáticamente `area_km2` con precisión geodésica (`poligono::geography`).
  - Incluye `elevacion_min_msnm` y `elevacion_max_msnm` (`NUMERIC(8, 2)`), `creado_por`, `creado_en`, `actualizado_en`.
- **`puntos_geograficos`** (`RF-01.1` – `RF-01.4`):
  - Almacena coordenadas geográficas y elevaciones de puntos de estudio o referencia topográfica (separados de las estaciones de monitoreo).
  - Columnas: `id` (`UUID`), `zona_id` (`UUID REFERENCES zonas_estudio`), `nombre`, `descripcion`, `latitud` (`NUMERIC(10, 7)`), `longitud` (`NUMERIC(10, 7)`), `elevacion_msnm` (`NUMERIC(8, 2)`), `geom` (`GEOGRAPHY(PointZ, 4326)` calculado por trigger), `origen_dato` (`'manual' | 'csv' | 'excel' | 'geojson'`), `creado_por`, `creado_en`.
- **`modelos_dem`** (`RF-02.1` – `RF-02.3`):
  - Guarda los metadatos de cada Modelo Digital de Elevación (`.tif` / `.asc`) subido por el usuario y las rutas generadas por `rasterio`:
    - `ruta_archivo`: archivo DEM original en volumen persistente (o S3).
    - `ruta_heightmap_png`: imagen PNG RGB codificada en **Mapzen Terrarium** para renderizado eficiente en `TerrainLayer`.
    - `ruta_textura_png`: textura hipsométrica opcional generada automáticamente.
    - `bbox_oeste`, `bbox_sur`, `bbox_este`, `bbox_norte` (`NUMERIC(10, 7)`) y `bbox` (`GEOMETRY(Polygon, 4326)`).
    - `resolucion_metros`, `elevacion_min_msnm`, `elevacion_max_msnm`, `formato` (`'GeoTIFF' | 'ASCII_GRID'`).

### 2.3 Estaciones de Monitoreo (`RF-03`)
- **`estaciones`**:
  - `id` (`UUID`), `codigo` (`VARCHAR(30) UNIQUE`), `nombre`, `descripcion`, `ubicacion_texto` (`VARCHAR(255)`).
  - Coordenadas explícitas con validación: `latitud NUMERIC(10, 7) CHECK (-90..90)`, `longitud NUMERIC(10, 7) CHECK (-180..180)`, `elevacion_msnm NUMERIC(8, 2) CHECK (-500..9000)`.
  - `geom GEOGRAPHY(PointZ, 4326) NOT NULL` poblado automáticamente por el trigger `trg_sync_estacion_geom`.
  - `zona_id`, `activa BOOLEAN DEFAULT TRUE`, `creado_por`, `creado_en`, `actualizado_en`.
- **`historial_estaciones`** (`RF-03.5`, `RF-03.6`):
  - Bitácora de auditoría de estaciones (`CREACION`, `EDICION`, `ACTIVACION`, `DESACTIVACION`, `MANTENIMIENTO`) con `estacion_id`, `accion`, `detalle`, `usuario_id`, `fecha_hora`.

### 2.4 Mediciones de Contaminantes y Meteorología (`RF-04`, `RF-05`)
> **Decisión arquitectónica (Modelo Vertical + `NUMERIC(12, 6)`):** Se adopta el esquema normalizado vertical para cumplir con la precisión matemática estricta de `AGENTS.md` (`NUMERIC(12, 6)`) y alinear directamente las cargas manuales y masivas CSV/Excel.

- **`mediciones_contaminantes`** (`RF-04`):
  - `id BIGSERIAL PRIMARY KEY`
  - `estacion_id UUID NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE`
  - `fecha_hora TIMESTAMPTZ NOT NULL`
  - `contaminante VARCHAR(20) CHECK IN ('PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3')`
  - `valor NUMERIC(12, 6) NOT NULL CHECK (valor >= 0)`
  - `unidad VARCHAR(15) NOT NULL CHECK (unidad IN ('ug/m3', 'ppm'))`
  - `origen_dato VARCHAR(20) NOT NULL DEFAULT 'manual' CHECK (origen_dato IN ('manual', 'csv', 'excel'))`
  - `registrado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL`
  - `creado_en`, `actualizado_en`
  - `UNIQUE (estacion_id, fecha_hora, contaminante)`
- **`mediciones_meteorologicas`** (`RF-05`):
  - `id BIGSERIAL PRIMARY KEY`
  - `estacion_id UUID NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE`
  - `fecha_hora TIMESTAMPTZ NOT NULL`
  - `temperatura_c NUMERIC(12, 6) CHECK (temperatura_c BETWEEN -60 AND 65)`
  - `velocidad_viento NUMERIC(12, 6) CHECK (velocidad_viento >= 0 AND velocidad_viento <= 200)`
  - `unidad_viento VARCHAR(10) NOT NULL DEFAULT 'm/s' CHECK (unidad_viento IN ('m/s', 'km/h'))`
  - `direccion_viento_grados NUMERIC(12, 6) CHECK (direccion_viento_grados BETWEEN 0 AND 360)`
  - `direccion_cardinal VARCHAR(5)`
  - `registrado_por`, `creado_en`, `actualizado_en`
  - `UNIQUE (estacion_id, fecha_hora)`

### 2.5 Umbrales Configurables y Auditoría de Reportes (`RF-04.10`, `RF-07.2`, `RF-09`)
- **`umbrales_configuracion`**:
  - Una fila por contaminante (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`).
  - `unidad` canónica (`ug/m3` o `ppm`), `rango_min_valido`, `rango_max_valido`, `nivel_moderado`, `nivel_alto`, `nivel_critico` (todos `NUMERIC(12, 6)`), con restricción `CHECK (rango_min_valido <= nivel_moderado AND nivel_moderado < nivel_alto AND nivel_alto < nivel_critico AND nivel_critico <= rango_max_valido)`.
  - Clasificación resultante:
    - `[rango_min_valido, nivel_moderado)` $\rightarrow$ `BUENO` (`#00E400`)
    - `[nivel_moderado, nivel_alto)` $\rightarrow$ `MODERADO` (`#FFFF00`)
    - `[nivel_alto, nivel_critico)` $\rightarrow$ `ALTO` (`#FF7E00`)
    - `[nivel_critico, rango_max_valido]` $\rightarrow$ `CRITICO` (`#FF0000`)
- **`reportes_generados`**:
  - Registro opcional de auditoría de exportaciones PDF (`POR_CONTAMINANTE`, `POR_ESTACION`, `ZONAS_CRITICAS`).

---

## 3. Datos Iniciales (`database/seed.sql`)
`seed.sql` es **idempotente** (`ON CONFLICT DO NOTHING`) e inserta:
1. Los 4 roles base: `administrador`, `tecnico_ambiental`, `analista_ambiental`, `usuario_consulta`.
2. Usuario administrador inicial:
   - Email: `admin@atmosmap.org`
   - Contraseña inicial de desarrollo: `AdminAtmos2026!` (cambiar tras el primer despliegue en AWS).
3. Umbrales iniciales de referencia para los **6 contaminantes** (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`).

### 3.1 Datos de Demostración Opcionales (`database/seed_demo.sql`)
Para facilitar la demo y la carga masiva del CSV de ejemplo (`database/sample_data/mediciones_ejemplo.csv`), existe un script opcional **idempotente** que inserta:
- 3 estaciones con códigos `EST-01`, `EST-02`, `EST-03` (coordenadas CDMX).
- Mediciones de contaminantes que coinciden exactamente con el CSV de ejemplo.
- Variables meteorológicas de muestra (temperatura, viento, dirección cardinal).

**Uso local con Docker Compose:**
```bash
docker compose up -d db        # la primera vez crea el volumen y corre 01_init, 02_seed, 03_seed_demo
docker compose up -d backend   # backend listo en http://localhost:8000
```

> **Importante:** Los scripts en `/docker-entrypoint-initdb.d/` **solo se ejecutan en un volumen nuevo**. Si ya existe un volumen `postgres_data` (ej. de un `docker compose up` previo), los seeds **no vuelven a correr**. Para re-sembrar desde cero:
> ```bash
> docker compose down -v       # elimina el volumen y los datos
> docker compose up -d db      # vuelve a ejecutar init.sql, seed.sql y seed_demo.sql
> ```
> En producción (AWS RDS) **no** se usa `seed_demo.sql`; se ejecuta solo `init.sql` y `seed.sql`.

---

## 4. Guía de Despliegue en AWS RDS (Para Ryoko — Video de Despliegue)
1. En la consola de **AWS RDS**, crear una base de datos **PostgreSQL 16** (plantilla *Capa gratuita* `db.t3.micro` o `db.t4g.micro`).
2. Configurar nombre de base de datos inicial: `atmosmap`.
3. En **Conectividad / VPC Security Group**:
   - Permitir tráfico entrante **PostgreSQL (`TCP 5432`)** desde el *Security Group* de la instancia EC2 de Nafate y temporalmente desde la IP pública de Ryoko para inicializar el esquema.
   - Recomendación: habilitar acceso público solo durante la carga inicial o usar túnel SSH vía EC2 si la instancia es privada.
4. Conectarse con `psql` o DBeaver y ejecutar en orden:
   ```bash
   psql "postgresql://<user>:<pass>@<rds-endpoint>:5432/atmosmap?sslmode=require" -f database/init.sql
   psql "postgresql://<user>:<pass>@<rds-endpoint>:5432/atmosmap?sslmode=require" -f database/seed.sql
   ```
5. Verificar extensión espacial y datos iniciales:
   ```sql
   SELECT PostGIS_Full_Version();
   SELECT nombre FROM roles;
   SELECT contaminante, unidad, nivel_moderado, nivel_alto, nivel_critico FROM umbrales_configuracion;
   ```
6. Entregar a Nafate la cadena de conexión para el `.env` de EC2:
   `DATABASE_URL=postgresql+asyncpg://<user>:<pass>@<rds-endpoint>:5432/atmosmap?ssl=require`
