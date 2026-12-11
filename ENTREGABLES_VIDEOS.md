# ENTREGABLES_VIDEOS.md — Registro Histórico de Videos (AtmosMap)

> ## Estado: CERRADO
> Los videos de **Marketing**, **Diseño/Código/Implementación** y **Despliegue en AWS**
> **ya fueron creados**.
>
> Este documento es únicamente un **registro histórico** de los videos creados. El tema de los
> videos está cerrado: **no se grabarán, reeditarán ni modificarán**, y no forma parte del
> trabajo pendiente del equipo ni de los agentes de IA. Cualquier cambio futuro en el código
> o en esta documentación no implica rehacer los videos.

---

## 1. Ubicación de la Entrega

Carpeta compartida de Google Drive con permiso *"Cualquier persona con el enlace puede ver"*,
organizada en:

- `01_Marketing/`
- `02_Diseno_Codigo_Implementacion/`
- `03_Despliegue_AWS/`

---

## 2. Videos Registrados

| # | Carpeta | Video | Integrante(s) | Tema registrado |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `01_Marketing/` | Video de Marketing | Equipo | Valor de AtmosMap como plataforma geoespacial 3D para monitoreo ambiental |
| 2 | `02_Diseno_Codigo_Implementacion/` | Video de Diseño, Código e Implementación | Ryoko, Nafate y Sebas | Arquitectura, base de datos, algoritmos, seguridad y frontend funcionando |
| 3 | `03_Despliegue_AWS/` | Video 3A — AWS RDS | Ryoko | PostgreSQL 16 + PostGIS en RDS |
| 4 | `03_Despliegue_AWS/` | Video 3B — AWS EC2 | Nafate | FastAPI + Docker + Nginx + Let's Encrypt |
| 5 | `03_Despliegue_AWS/` | Video 3C — AWS Amplify | Sebas | Frontend en Amplify e integración end-to-end |

---

## 3. Contenido Registrado por Video

### 3.1 Video de Marketing

- Problema de la contaminación del aire en zonas urbanas y topográficas, y limitación de
  ver solo tablas sin contexto espacial ni elevación.
- Demo visual con datos cargados: terreno 3D desde DEM, rotación, inclinación y exageración
  vertical.
- Selección de contaminante (`PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, `O3`) y cambio entre
  **IDW** y **Kriging**.
- Explicación de puntos **Medidos** (estaciones reales) frente a superficie **Estimada**.
- Mapa de calor de **Zonas Críticas** y alertas según umbrales.
- Analítica, roles, reportes PDF/PNG y cierre con la arquitectura en AWS
  (RDS + EC2 + Amplify).

### 3.2 Video de Diseño, Código e Implementación

**Bloque 1 — Ryoko: Base de Datos, Seguridad e Ingesta**

- Esquema en `database/init.sql` y `database/seed.sql`: PostGIS
  (`GEOGRAPHY(PointZ, 4326)`, `GEOMETRY(Polygon, 4326)`), precisión `NUMERIC(12, 6)` y
  triggers automáticos.
- Autenticación JWT, hash `bcrypt`, dependencia `require_roles` para los 4 roles y bitácora
  `historial_estaciones`.
- Carga masiva CSV/Excel con Pandas, normalización de unidades y validación contra
  `umbrales_configuracion`.

**Bloque 2 — Nafate: Geografía, DEM y Matemáticas de Interpolación**

- Procesamiento de GeoTIFF/ASC con `rasterio` + codificación **Mapzen Terrarium PNG**
  (`heightmap.png` + `texture.png`).
- Motor con `numpy.float64`: **IDW** (`SciPy cKDTree`, pesos $1/d^p$) y **Kriging Ordinario**
  (`PyKrige`), regla de mínimo 3 estaciones y separación `"medido"` vs. `"estimado"`.
- Consultas `date_trunc` para comparación temporal y correlación meteorológica.

**Bloque 3 — Sebas: Frontend, Renderizado 3D y Reportes**

- Aplicación **JavaScript vanilla + Vite 8.4.1** con estado global en `src/main.js` (objeto `st`),
  sin React ni store externo.
- Mapa 2D con **Leaflet 1.9**: estaciones, puntos de referencia, zonas GeoJSON y editor de
  polígonos.
- Visor 3D con **Three.js 0.160** y `OrbitControls`: malla del DEM, textura hipsométrica,
  superficie interpolada y estaciones elevadas.
- Gráficas con **Canvas 2D** propio (`src/analytics.js`) y reportes con **jsPDF +
  html2canvas**.

### 3.3 Videos de Despliegue en AWS

- **Video 3A — Ryoko (AWS RDS + PostgreSQL/PostGIS):** creación de la instancia RDS
  PostgreSQL 16, VPC/Security Group en el puerto `5432`, ejecución de `database/init.sql` y
  `database/seed.sql`, y verificación con `SELECT PostGIS_Full_Version();`.
- **Video 3B — Nafate (AWS EC2 + Docker + Nginx + Let's Encrypt):** instancia `t3.small`
  Ubuntu 24.04, puertos `22`, `80` y `443`, configuración de `.env` con la URL de RDS,
  `docker compose up -d`, dominio DuckDNS, Nginx + `certbot` y prueba de
  `https://<dominio>/docs`.
- **Video 3C — Sebas (AWS Amplify + Integración End-to-End):** conexión del repositorio
  `RyuheiRG/AtmosMap` (rama `main`, directorio raíz `frontend`), reglas de redirección SPA,
  variable `VITE_API_URL` con `https://`, build exitoso y prueba completa en la URL pública
  de Amplify (login, visor 3D, interpolación y descarga PDF).

---

## 4. Nota Final

No hay acciones pendientes sobre los videos. Este archivo no debe usarse como guion ni como
checklist para nuevas grabaciones; se conserva solo como evidencia y referencia histórica.
