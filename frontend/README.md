# AireMon — Frontend (parte de Sebas)

Mapa interactivo 2D, terreno 3D desde DEM y reportes PDF del **Sistema de Monitoreo de
Contaminación del Aire (AtmosMap)**. Pensado para integrarse con el backend real
[`RyuheiRG/AtmosMap`](https://github.com/RyuheiRG/AtmosMap) y, si no hay API, funcionar
en modo demostración con datos de San Cristóbal de las Casas.

## Requerimientos cubiertos

| Requerimiento | Dónde | Notas |
|---|---|---|
| RF-02.1 / 02.2 Importar y procesar DEM | `src/terrain.js` | ESRI ASCII (`.asc`), matriz CSV/TXT y GeoTIFF (`.tif`) |
| RF-02.3 – 02.6 Superficie 3D, rotar/zoom/desplazar, estaciones | `src/viewer3d.js` | Three.js + OrbitControls, exageración vertical |
| RF-01.4 / 03.7 Puntos geográficos y estaciones en el mapa | `src/map.js` | Capas Leaflet con panes y popups |
| RF-06.3 / 06.4 Escalas de color por nivel | `src/colors.js` | 4 niveles alineados a los umbrales del backend |
| RF-06.7 Interpolación IDW | `src/api.js` + `src/interpolation.js` | Usa `POST /mapas/interpolar`; IDW local de respaldo |
| RF-06.8 Mapa interpolado sobre el terreno 3D | `src/viewer3d.js` | Textura compuesta terreno + superficie |
| RF-06.9 Exportar mapa a imagen/PDF | `src/report.js` | PNG con encabezado y PDF A4 |
| RF-07.4 Mapa de calor de zonas críticas | `src/interpolation.js` | Realza solo valores sobre el umbral crítico |
| RF-09.1 Reporte por contaminante | `src/report.js` | Mapa, estadísticas, gráfica y tabla |
| RF-09.2 Reporte por estación | `src/report.js` | Resumen por contaminante, serie de tiempo y últimos registros |

> El **Video 3C** (compilación y despliegue) se deja fuera de esta entrega por acuerdo.

## Ejecutar

```bash
npm install
cp .env.example .env     # opcional: define VITE_API_URL
npm run dev              # desarrollo (http://localhost:5173)
npm run test             # pruebas de terreno, escalas e interpolación
npm run build            # genera /dist
npm run preview          # sirve /dist localmente
```

Sin `VITE_API_URL` la app arranca en **modo demostración**: 8 estaciones simuladas,
umbrales del backend y un DEM sintético que cubre toda el área de estudio.
Con `VITE_API_URL` definida se muestra el formulario de inicio de sesión.

## Probar la API en local (mock)

Para revisar la integración sin levantar el backend completo (Docker/PostgreSQL) se
incluye `mock-api/server.mjs`: un servidor sin dependencias que replica los contratos
de `/api/v1` (mismos campos que `RyuheiRG/AtmosMap`), incluido un DEM Terrarium.

En una terminal:

```bash
node mock-api/server.mjs            # escucha en http://localhost:5055
```

En otra terminal, arranca el frontend apuntando al mock:

```bash
VITE_API_URL=http://localhost:5055 npm run dev
```

Abre la URL que muestra Vite, despliega **Conexión con la API** e inicia sesión con
cualquier correo y contraseña no vacíos (por ejemplo `admin@atmosmap.org` / `demo`).
El mock acepta cualquier credencial y devuelve un JWT de prueba.

> `mock-api/` es solo para desarrollo y pruebas; no forma parte del build de producción.
> Para usar el backend real basta con cambiar `VITE_API_URL` a su URL.

## Conexión con el backend real

`VITE_API_URL` acepta cualquiera de estos formatos:

| Valor | Base usada |
|---|---|
| `https://host` | `https://host/api/v1` |
| `https://host/api` | `https://host/api/v1` |
| `https://host/api/v1` | `https://host/api/v1` |

La sesión se guarda en `localStorage` (`atmosmap.token`). Si el backend responde `401`,
la app limpia la sesión y vuelve a la vista de demostración.

### Endpoints consumidos

| Método | Endpoint | Uso en la interfaz |
|---|---|---|
| `POST` | `/auth/login` | Inicio de sesión (JWT) |
| `GET` | `/auth/me` | Validar sesión al recargar |
| `GET` | `/estaciones?activa=true` | Estaciones del mapa y 3D |
| `GET` | `/puntos-geograficos` | Capa de puntos de referencia |
| `GET` | `/zonas` | Zonas de estudio (GeoJSON) |
| `GET` | `/umbrales` | Escalas de color configurables |
| `GET` | `/dem` | Lista de DEM del servidor (heightmap + textura) |
| `GET` | `/mediciones/contaminantes` | Mediciones reales por estación |
| `POST` | `/mapas/interpolar` | Superficie interpolada (IDW/Kriging) |
| `GET` | `/analitica/zonas-criticas` | Ranking y puntos críticos |
| `GET` | `/estaciones/{id}/historial` | Reporte por estación |

Todas las peticiones (excepto el login) envían `Authorization: Bearer <access_token>`.
El adaptador en `src/api.js` normaliza nombres de campos (`latitud`/`lon`,
`elevacion_msnm`, `fecha_hora`, etc.) y acepta tanto la superficie de interpolación
punto a punto del backend como una malla `{rows, cols, bbox, values}`.

### DEM del servidor

Los DEM del backend se publican como *heightmap* Terrarium (RGB) más una textura
opcional. El cliente descarga ambos, decodifica las elevaciones con
`elevation_decoder` y construye la malla 3D y el sombreado. Si la descarga falla,
se usa el terreno de ejemplo o un archivo local.

## Umbrales de color

Coinciden con `database/seed.sql` del backend y se pueden reemplazar en tiempo de
ejecución desde `GET /umbrales`:

| Contaminante | Moderado | Alto | Crítico |
|---|---|---|---|
| PM2.5 (µg/m³) | 12 | 35.5 | 55.5 |
| PM10 (µg/m³) | 54 | 155 | 255 |
| NO₂ (µg/m³) | 40 | 100 | 200 |
| SO₂ (µg/m³) | 40 | 125 | 350 |
| CO (ppm) | 4.5 | 9.5 | 15.5 |
| O₃ (µg/m³) | 100 | 160 | 240 |

Cada contaminante tiene 4 niveles: **Bueno**, **Moderado**, **Alto** y **Crítico**,
más el estado **Sin dato**.

## Importar un DEM

En el panel **Terreno (DEM)** puedes:

1. Elegir un DEM ya cargado en el backend (si hay sesión).
2. Subir un archivo `.asc`, `.csv`, `.txt`, `.tif` o `.tiff`.
3. Usar el terreno de ejemplo (`public/ejemplos/dem-ejemplo.asc`).

El DEM de ejemplo cubre el área de las 8 estaciones. Si un archivo no cubre alguna
estación, la interfaz avisa cuántas quedan fuera.

## Despliegue

**Opción A — AWS Amplify:** `amplify.yml` ya ejecuta pruebas y build. Define
`VITE_API_URL` en las variables de entorno del servicio.

**Opción B — S3 + CloudFront:**

```bash
VITE_API_URL=https://tu-api npm run build
aws s3 sync dist/ s3://NOMBRE-BUCKET --delete
aws cloudfront create-invalidation --distribution-id ID --paths "/*"
```

Habilita CORS en el backend para el dominio del frontend y usa HTTPS en la API.
