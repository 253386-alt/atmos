# FRONTEND.md — Interfaz Web 2D/3D y Reportes (JavaScript + Leaflet + Three.js)

**Responsable:** Sebas  
**Requerimientos cubiertos:** `RF-01.4/01.5`, `RF-02`, `RF-03.7`, `RF-04.9` (edición), `RF-05.7` (visualización), `RF-06` (visualización/exportación), `RF-07.4/07.7`, `RF-09`  
**Servicio de Despliegue:** Vercel conectado al repositorio GitHub  
**Contratos JSON:** Ver [../CONTRATOS_API.md](../CONTRATOS_API.md).

---

## 1. Stack Tecnológico Real

La interfaz **no usa React ni Deck.gl**. Es una aplicación de **JavaScript vanilla con módulos ES**, empaquetada por **Vite**, que consume la API FastAPI de AtmosMap.

| Área | Tecnología | Uso |
| :--- | :--- | :--- |
| Build y servidor | **Vite 8.4.1** | `npm run dev`, build a `/dist`, variables `VITE_*` |
| Lenguaje | **JavaScript ES2022** (módulos, sin TypeScript) | `src/*.js` |
| Mapa 2D | **Leaflet 1.9** | Estaciones, puntos, zonas GeoJSON, interpolación en canvas y editor de polígonos |
| Terreno 3D | **Three.js 0.160** + `OrbitControls` | Malla del DEM, textura hipsométrica y estaciones elevadas |
| DEM | **GeoTIFF 3.x** + parser propio | `.asc`, matriz CSV/TXT y `.tif/.tiff` (Terrarium PNG desde la API) |
| Gráficas | **Canvas 2D** propio (`src/analytics.js`) | Series temporales y dispersión de correlación, sin dependencias |
| Reportes | **jsPDF** + **html2canvas** | PDF A4 y PNG del mapa |
| Pruebas | **node:test** | `tests/core.test.mjs` |
| Estilos | **CSS propio** con variables | `src/style.css`, diseño responsive |

> Los videos de entrega ya fueron creados; el tema está cerrado y este
> documento no cubre su grabación. Ver [../ENTREGABLES_VIDEOS.md](../ENTREGABLES_VIDEOS.md).

---

## 2. Arquitectura de Carpetas

```text
frontend/
├── index.html                 # Shell de la app: panel, mapa 2D, visor 3D y modal de gestión
├── amplify.yml                # Build alternativo para AWS Amplify (Vercel usa vercel.json)
├── .nvmrc                     # Node 22 (requerido por Vite 8)
├── .env.example               # VITE_API_URL de ejemplo
├── mock-api/
│   └── server.mjs             # API simulada sin dependencias (auth, CRUD, analítica y DEM)
├── public/
│   └── ejemplos/dem-ejemplo.asc
├── src/
│   ├── main.js                # Arranque, estado global, carga API/demo, eventos y exportaciones
│   ├── api.js                 # Cliente fetch: sesión JWT, CRUD, interpolación, analítica y DEM
│   ├── map.js                 # Leaflet: capas, popups, zonas y editor de vértices
│   ├── viewer3d.js            # Three.js: terreno, superficie interpolada y estaciones
│   ├── terrain.js             # Parseo de DEM (.asc, CSV, GeoTIFF) y utilidades de elevación
│   ├── interpolation.js       # IDW local, malla→canvas y mapa de calor
│   ├── colors.js              # Umbrales, unidades, niveles, leyenda y formato numérico
│   ├── demo.js                # Datos de demostración de San Cristóbal de las Casas
│   ├── analytics.js           # Series temporales, dispersión y coeficiente de Pearson
│   ├── gestion.js             # Modal de gestión por rol (CRUD + analítica + umbrales)
│   ├── report.js              # PDF/PNG: contaminante, estación y zonas críticas
│   └── style.css              # Tema visual, layout responsive y estilos del modal
└── tests/
    └── core.test.mjs          # 22 pruebas de terreno, interpolación, colores y analítica
```

No hay router ni store externo: `main.js` mantiene un objeto `st` con el estado de la
sesión, catálogos, umbrales, malla interpolada y DEM. El modal de gestión trabaja sobre
ese mismo estado mediante callbacks (`recargarEstaciones`, `recargarZonas`,
`recargarUmbrales`).

---

## 3. Funcionalidades Implementadas

### 3.1 Mapa 2D y capas (`src/map.js`)
- Estaciones con color según el nivel del contaminante activo y popup con valor y unidad.
- Puntos geográficos de referencia (`GET /puntos-geograficos`).
- Zonas de estudio como polígonos GeoJSON (`GET /zonas`).
- Superficie interpolada y mapa de calor dibujados en `<canvas>` sobre el mapa.
- Puntos críticos animados sobre el umbral crítico (`GET /analitica/zonas-criticas`).
- Panes propios de Leaflet (`interpPane`, `calorPane`, `dibujoPane`) para controlar el orden.

### 3.2 Editor de zonas de estudio (`RF-01.5`)
El botón **Dibujar en el mapa** del modal de gestión activa un modo de edición:
1. Cada clic sobre el mapa agrega un vértice; se necesitan al menos 3.
2. Los vértices se pueden arrastrar y se eliminan con clic derecho.
3. **Terminar** valida el anillo y vuelve al modal con el GeoJSON listo.
4. **Guardar** crea (`POST /zonas`) o actualiza (`PUT /zonas/{id}`) la zona.
5. **Eliminar** borra la zona (`DELETE /zonas/{id}`).

El GeoJSON se envía como `{"type":"Polygon","coordinates":[[[lon,lat],...]]}` con el
primer punto repetido al final, tal como exige el backend.

### 3.3 Gestión de datos por rol (`src/gestion.js`)
El botón **Gestión** de la barra superior abre un modal con pestañas filtradas por el rol
del JWT. La matriz aplicada es:

| Pestaña | administrador | tecnico_ambiental | analista_ambiental | usuario_consulta |
| :--- | :---: | :---: | :---: | :---: |
| Estaciones | ✅ | ✅ | — | — |
| Mediciones | ✅ | ✅ | — | — |
| Zonas | ✅ | — | ✅ | — |
| Analítica | ✅ | ✅ | ✅ | ✅ |
| Usuarios y umbrales | ✅ | — | — | — |
| Subir DEM al servidor | ✅ | — | ✅ | — |

- **Estaciones:** alta y edición con código, nombre, descripción, ubicación, lat/lon,
  elevación y zona; activar/desactivar con `PATCH /estaciones/{id}/estado`.
- **Mediciones:** captura manual con unidad automática (`ug/m3` salvo CO → `ppm`) e
  importación CSV/Excel por `POST /mediciones/importar`; se muestran los errores por fila.
- **Zonas:** alta, edición, redibujado y borrado (ver 3.2).
- **Analítica:** comparativa temporal (`GET /analitica/comparar`) con variación porcentual
  y correlación contaminante–meteorología (`GET /analitica/correlacion-meteo`) con `r` de
  Pearson, fuerza y sentido.
- **Usuarios y umbrales:** CRUD de usuarios (`GET/POST/PATCH/DELETE /usuarios`) y edición
  de los cinco valores de umbral por contaminante (`PATCH /umbrales/{contaminante}`).
  Se valida `mínimo ≤ moderado < alto < crítico ≤ máximo` antes de enviar.
- **DEM:** subida multipart al backend (`POST /dem/subir`) solo para administrador y
  analista; luego se recarga la lista con `GET /dem`.

Los roles no autorizados ni siquiera ven la pestaña; además el backend vuelve a validar
el JWT y el rol en cada endpoint de escritura.

### 3.4 Terreno 3D (`RF-02`)
- `viewer3d.js` construye una malla con la elevación del DEM y la pinta con textura
  hipsométrica; la superficie interpolada se aplica como textura compuesta.
- Controles: rotar, zoom, desplazar, exageración vertical (0.2×–4×) y recentrado.
- Estaciones elevadas sobre el terreno y marcadores de puntos críticos.
- Si el DEM del servidor falla, se usa el terreno de ejemplo o el archivo local.

### 3.5 Reportes (`RF-06.9`, `RF-09`)
- **Mapa PNG** y **Mapa PDF** con título, subtítulo, leyenda y atribución.
- **3D PNG** del canvas de Three.js.
- **Reporte por contaminante:** estadísticas, gráfica, tabla de estaciones y mapa.
- **Reporte por estación:** resumen por contaminante, serie de tiempo, últimos registros y
  **tabla de meteorología reciente** (temperatura, viento y dirección) cuando la API la envía.
- **Reporte de zonas críticas:** KPIs, ranking de estaciones y puntos críticos.

---

## 4. Ejecutar y Probar

```bash
npm install
cp .env.example .env     # opcional: define VITE_API_URL
npm run dev              # http://localhost:5173
npm run test             # 22 pruebas con node:test
npm run build            # genera /dist
npm run preview          # sirve /dist localmente
```

Sin `VITE_API_URL` la app arranca en **modo demostración**: 8 estaciones simuladas,
umbrales del backend y un DEM sintético que cubre toda el área de estudio. Con
`VITE_API_URL` definida se muestra el formulario de inicio de sesión.

### 4.1 Mock local (sin Docker)

`mock-api/server.mjs` replica los contratos reales y ahora soporta escrituras, RBAC y
analítica. No requiere dependencias:

```bash
node mock-api/server.mjs                    # http://localhost:5055/api/v1
VITE_API_URL=http://localhost:5055 npm run dev
```

Credenciales del mock (cualquier contraseña de 8+ caracteres):

| Correo | Rol |
| :--- | :--- |
| `admin@atmosmap.org` | `administrador` |
| `tecnico@atmosmap.org` | `tecnico_ambiental` |
| `analista@atmosmap.org` | `analista_ambiental` |
| `consulta@atmosmap.org` | `usuario_consulta` |

Endpoints simulados: login/logout/me, estaciones (GET/POST/PUT/PATCH estado), zonas
(GET/POST/PUT/PATCH/DELETE), mediciones (GET/POST/importar), usuarios (GET/POST/PATCH/DELETE),
umbrales (GET/PATCH), DEM (GET/subir), interpolación, zonas críticas, comparativa y
correlación meteorológica. El estado vive en memoria y se reinicia al detener el proceso.

> `mock-api/` es solo para desarrollo y pruebas; no forma parte del build de producción.

---

## 5. Conexión con el Backend Real

`VITE_API_URL` acepta cualquiera de estos formatos:

| Valor | Base usada |
| :--- | :--- |
| `https://host` | `https://host/api/v1` |
| `https://host/api` | `https://host/api/v1` |
| `https://host/api/v1` | se usa tal cual |

La sesión se guarda en `localStorage` (`atmosmap.token`). Si el backend responde `401`,
la app limpia la sesión y vuelve a la vista de demostración.

### 5.1 Endpoints consumidos

| Método | Endpoint | Uso en la interfaz |
| :--- | :--- | :--- |
| `POST` | `/auth/login` | Inicio de sesión (JWT) |
| `GET` | `/auth/me` | Validar sesión al recargar |
| `GET` | `/estaciones?activa=true` | Estaciones activas del mapa y 3D |
| `GET` | `/estaciones` | Todas las estaciones (gestión, incluidas inactivas) |
| `POST` / `PUT` | `/estaciones` · `/estaciones/{id}` | Alta y edición de estaciones |
| `PATCH` | `/estaciones/{id}/estado` | Activar/desactivar sin borrar historial |
| `GET` | `/estaciones/{id}/historial` | Reporte por estación y meteorología |
| `GET` | `/puntos-geograficos` | Capa de puntos de referencia |
| `GET` / `POST` / `PUT` / `DELETE` | `/zonas` | Zonas de estudio (GeoJSON Polygon) |
| `GET` | `/umbrales` | Escalas de color configurables |
| `PATCH` | `/umbrales/{contaminante}` | Edición de umbrales (admin) |
| `GET` | `/dem` | Lista de DEM del servidor (heightmap + textura) |
| `POST` | `/dem/subir` | Subida multipart de DEM al servidor |
| `GET` | `/mediciones/contaminantes` | Mediciones reales por estación |
| `POST` | `/mediciones/contaminantes` | Captura manual de mediciones |
| `POST` | `/mediciones/importar` | Importación CSV/Excel (multipart `file`) |
| `POST` | `/mapas/interpolar` | Superficie interpolada (IDW/Kriging) |
| `GET` | `/analitica/zonas-criticas` | Ranking y puntos críticos |
| `GET` | `/analitica/comparar` | Comparativa temporal con variación |
| `GET` | `/analitica/correlacion-meteo` | Pares contaminante–meteorología |
| `GET` / `POST` / `PATCH` / `DELETE` | `/usuarios` | Gestión de usuarios (admin) |

Todas las peticiones (salvo `POST /auth/login`) envían
`Authorization: Bearer <access_token>`; `POST /auth/logout` también requiere token. El
adaptador en `src/api.js` normaliza nombres de campos (`latitud`/`lon`, `elevacion_msnm`,
`fecha_hora`, etc.) y acepta tanto la superficie de interpolación punto a punto del backend
como una malla `{rows, cols, bbox, values}`.

### 5.2 Unidades aceptadas por el backend

`POST /mediciones/contaminantes` solo acepta `unidad` igual a **`ug/m3`** o **`ppm`**.
La interfaz la selecciona automáticamente: CO → `ppm`, resto → `ug/m3`
(`unidadBackend()` en `src/colors.js`). Para mostrar se usa `unidadBonita()`
(`µg/m³`, `ppm`).

### 5.3 DEM del servidor

Los DEM del backend se publican como *heightmap* Terrarium (RGB) más una textura
opcional. El cliente descarga ambos, decodifica las elevaciones con `elevation_decoder`
y construye la malla 3D y el sombreado. Si la descarga falla, se usa el terreno de
ejemplo o un archivo local.

---

## 6. CORS y Despliegue en Vercel

### 6.1 Variables de entorno

En **Vercel → Project Settings → Environment Variables** (Production y Preview):

| Variable | Valor |
| :--- | :--- |
| `VITE_API_URL` | `https://atmosmap.ddns.net/api/v1` (siempre HTTPS) |

Configuración del proyecto en Vercel:

| Ajuste | Valor |
| :--- | :--- |
| Root Directory | **`frontend`** (obligatorio) |
| Framework Preset | Vite |
| Build Command | vacío → por defecto `npm run build` |
| Install Command | vacío → por defecto `npm install` |
| Output Directory | vacío → por defecto `dist` |
| Node.js Version | **22.x** (Vite 8 requiere `>=20.19` o `>=22.12`) |
| Deployment Protection | **Desactivar Vercel Authentication en Production** (si no, el sitio redirige a login) |

> **No** dejes comandos personalizados con `npm --prefix frontend ...`: si el *Root*
> *Directory* ya es `frontend`, esos comandos apuntarían a `frontend/frontend` y el build
> falla con `The npm ci command can only install with an existing package-lock.json`.
> El repositorio no incluye `vercel.json`: la carpeta `frontend/` es un proyecto Vite
> autónomo y Vercel lo detecta solo. `amplify.yml` se conserva únicamente como
> alternativa histórica para AWS Amplify.

### 6.2 CORS del backend

El backend lee `CORS_ORIGINS` (lista separada por comas) y, opcionalmente,
`CORS_ORIGIN_REGEX` para orígenes dinámicos. Por defecto solo permite
`http://localhost:5173` y `http://127.0.0.1:5173`. Para Vercel hay que añadir el dominio
del frontend, por ejemplo:

```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,https://atmos-map-eight.vercel.app
```

Si se usan *preview deployments* (URLs con hash o rama), se puede permitir el patrón sin
listar cada URL:

```env
CORS_ORIGIN_REGEX=^https://atmos-map-[a-z0-9-]+\.vercel\.app$
```

Buenas prácticas:
- Incluir el dominio exacto de producción de Vercel (sin `/` final) y el dominio propio si existe.
- No usar `*` en producción junto con credenciales; para previews usar regex acotada al proyecto.
- Permitir los métodos `GET, POST, PUT, PATCH, DELETE, OPTIONS` y la cabecera
  `Authorization` (el cliente envía JWT).
- Reiniciar el backend tras cambiar `CORS_ORIGINS` o `CORS_ORIGIN_REGEX`.
- La API debe ser HTTPS con certificado válido; Vercel bloquea llamadas `http://` (mixed content).

### 6.3 Alternativa S3 + CloudFront

```bash
VITE_API_URL=https://tu-api npm run build
aws s3 sync dist/ s3://NOMBRE-BUCKET --delete
aws cloudfront create-invalidation --distribution-id ID --paths "/*"
```

---

## 7. Umbrales de Color

Coinciden con `database/seed.sql` del backend y se pueden reemplazar en tiempo de
ejecución desde `GET /umbrales` o editar desde la pestaña **Usuarios y umbrales**:

| Contaminante | Moderado | Alto | Crítico |
| :--- | ---: | ---: | ---: |
| PM2.5 (µg/m³) | 12 | 35.5 | 55.5 |
| PM10 (µg/m³) | 54 | 155 | 255 |
| NO₂ (µg/m³) | 40 | 100 | 200 |
| SO₂ (µg/m³) | 40 | 125 | 350 |
| CO (ppm) | 4.5 | 9.5 | 15.5 |
| O₃ (µg/m³) | 100 | 160 | 240 |

Cada contaminante tiene 4 niveles: **Bueno**, **Moderado**, **Alto** y **Crítico**, más
el estado **Sin dato**.

---

## 8. Pruebas y Verificación

`npm test` ejecuta 22 pruebas sobre lógica pura (sin DOM):

- Parseo de DEM ESRI ASCII/CSV y relleno de NODATA.
- Interpolación IDW, estadísticas de malla y estaciones fuera del DEM.
- Umbrales, normalización de contaminantes y unidades (`unidadBonita`, `unidadBackend`).
- Datos de demostración deterministas y bounding box.
- Coeficiente de Pearson (correlación perfecta, inversa, nula y datos faltantes).

La integración con el backend se verificó en navegador (Chromium + Playwright) contra el
mock: login por rol, CRUD de estaciones, captura e importación de mediciones, dibujo y
guardado de zonas, comparativa, correlación, usuarios y umbrales.
