# ENTREGABLES_VIDEOS.md — Guía de Videos y Evidencias (AtmosMap)

Checklist alineado a los requisitos del profesor para la entrega final del equipo (**Ryoko**, **Nafate** y **Sebas**) en Google Drive compartido.

---

## Reglas Generales de Grabación
1. **Rostro visible y narración:** En los videos de diseño/implementación y despliegue AWS se debe ver la pantalla grabada + **cámara minimizada con el rostro de quien explica**, hablando con claridad.
2. **Participación de los 3 integrantes:** Cada integrante debe aparecer explicando tanto código/diseño como su parte de despliegue en AWS.
3. **Entrega en Google Drive:** Crear una carpeta compartida con permiso *"Cualquier persona con el enlace puede ver"* y organizar subcarpetas:
   - `01_Marketing/`
   - `02_Diseno_Codigo_Implementacion/`
   - `03_Despliegue_AWS/`

---

## 1. Video de Marketing (Mínimo 3 min · Máximo 5 min)
**Objetivo:** Vender el valor de **AtmosMap** como plataforma geoespacial 3D para monitoreo ambiental.

- **0:00 – 0:45 | Problema y Propuesta:** Contaminación del aire en zonas urbanas/topográficas y limitación de ver solo tablas sin contexto espacial ni elevación.
- **0:45 – 2:30 | Demo Visual en Vivo (con datos cargados):**
  - Terreno 3D con relieve DEM (`TerrainLayer`), rotación e inclinación + exageración vertical.
  - Selección de contaminante (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`) y cambio entre **IDW** y **Kriging**.
  - Explicación clara de puntos **Medidos** (estaciones reales) vs. superficie **Estimada**.
  - Activación de mapa de calor de **Zonas Críticas** y alertas según umbrales.
- **2:30 – 4:00 | Analítica, Roles y Reportes:**
  - Carga rápida CSV/Excel, comparación entre fechas, correlación con temperatura/viento y descarga en 1 clic de reporte PDF + imagen PNG.
- **4:00 – 4:30 | Cierre:** Arquitectura en la nube (AWS RDS + EC2 + Amplify) y llamada a la acción.

---

## 2. Video de Diseño, Código e Implementación (Mínimo 15 min · Máximo 20 min)
**Objetivo:** Mostrar arquitectura, base de datos, algoritmos matemáticos, seguridad y código fuente funcionando.

- **Bloque 1 — Ryoko (~6 min): Base de Datos, Seguridad e Ingesta**
  - Esquema en [database/init.sql](database/init.sql) y [database/seed.sql](database/seed.sql): PostGIS (`GEOGRAPHY(PointZ, 4326)`, `GEOMETRY(Polygon, 4326)`), precisión `NUMERIC(12, 6)` y triggers automáticos.
  - Autenticación JWT, hash `bcrypt`, dependencia `require_roles` para los 4 roles y bitácora `historial_estaciones`.
  - Carga masiva CSV/Excel con Pandas, normalización de unidades y validación contra `umbrales_configuracion`.
- **Bloque 2 — Nafate (~6 min): Geografía, DEM y Matemáticas de Interpolación**
  - Procesamiento de GeoTIFF/ASC con `rasterio` + codificación **Mapzen Terrarium PNG** (`heightmap.png` + `texture.png`).
  - Motor con `numpy.float64`: **IDW** (`SciPy cKDTree`, pesos $1/d^p$) y **Kriging Ordinario** (`PyKrige`), regla de mínimo 3 estaciones y separación `"medido"` vs. `"estimado"`.
  - Consultas `date_trunc` para comparación temporal y correlación meteorológica.
- **Bloque 3 — Sebas (~6 min): Frontend React, Renderizado 3D y Reportes**
  - Estructura por roles en `useAppStore` y clientes Axios (`CONTRATOS_API.md`).
  - Integración MapLibre + Deck.gl (`TerrainLayer`, `GridCellLayer`, `HeatmapLayer`, `ColumnLayer`), leyenda `Medido vs. Estimado` y dibujo de polígonos.
  - Gráficas con Recharts y generación de PNG (`preserveDrawingBuffer: true`) + PDFs con `jsPDF`.

---

## 3. Videos de Despliegue en AWS (Sin límite de tiempo · Varios videos permitidos)
Cada integrante graba su flujo paso a paso en consola de AWS con cámara minimizada y audio:

- **Video 3A — Ryoko (AWS RDS + PostgreSQL/PostGIS):**
  1. Creación de instancia RDS PostgreSQL 16.
  2. Configuración de VPC / Security Group (puerto `5432`).
  3. Conexión desde `psql`/DBeaver, ejecución de `database/init.sql` y `database/seed.sql`.
  4. Verificación con `SELECT PostGIS_Full_Version();` y tablas creadas.
- **Video 3B — Nafate (AWS EC2 + Docker + Nginx + Let's Encrypt):**
  1. Creación de instancia EC2 (`t3.small` Ubuntu) y apertura de puertos `22`, `80`, `443`.
  2. Clonado del repo, configuración de `.env` con la URL de RDS y `docker compose up -d`.
  3. Configuración de dominio (DuckDNS) + Nginx (`backend/nginx/atmosmap.conf`) + certificado SSL con `certbot`.
  4. Prueba en vivo de `https://<tu-dominio>/docs`.
- **Video 3C — Sebas (AWS Amplify + Integración End-to-End):**
  1. Conexión del repositorio `RyuheiRG/AtmosMap` (rama `main`, directorio raíz `frontend`) en AWS Amplify.
  2. Configuración de reglas de redirección SPA y variable `VITE_API_URL` en `https://`.
  3. Build exitoso y prueba completa en la URL pública de Amplify (login, visor 3D, interpolación y descarga PDF).
