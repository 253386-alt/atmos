# AGENTS.md — Sistema de Monitoreo de Contaminación del Aire (AtmosMap)

Este documento es la guía maestra de arquitectura y coordinación para los agentes de IA y desarrolladores que trabajan en la plataforma web geoespacial de monitoreo y modelado tridimensional de contaminación atmosférica.

## 1. Objetivo del Sistema
Desarrollar una plataforma web geoespacial (**AtmosMap**) que permita registrar, analizar, interpolar espacialmente y visualizar en 2D y 3D la concentración de contaminantes atmosféricos ($\text{PM}_{2.5}$, $\text{PM}_{10}$, $\text{NO}_2$, $\text{SO}_2$, $\text{CO}$, $\text{O}_3$) y variables meteorológicas sobre un terreno topográfico real.

---

## 2. División de Responsabilidades del Equipo
Cada módulo pertenece a un integrante específico para evitar conflictos de código y alinear el despliegue en AWS y Vercel:

| Integrante | Módulos Asignados | Requerimientos Funcionales | Archivos de Especificación | Servicio de Despliegue |
| :--- | :--- | :--- | :--- | :--- |
| **Ryoko** | Base de Datos, Seguridad e Ingesta | `RF-03`, `RF-04`, `RF-05`, `RF-10` | [database/DB.md](database/DB.md) y [backend/BACKEND.md](backend/BACKEND.md) (Módulo A) | **AWS RDS** (PostgreSQL 16 + PostGIS) |
| **Nafate** | Backend Geoespacial, Interpolación y Analítica | `RF-01`, `RF-02` (procesamiento DEM), `RF-06` (cálculo), `RF-07`, `RF-08` | [backend/BACKEND.md](backend/BACKEND.md) (Módulo B) | **AWS EC2** (FastAPI + Docker + Nginx + Let's Encrypt) |
| **Sebas** | Frontend Web, Renderizado 3D y Reportes | `RF-01.4/01.5` (UI), `RF-02` (3D), `RF-06` (visual/export), `RF-07.4/07.7`, `RF-09` | [frontend/FRONTEND.md](frontend/FRONTEND.md) | **Vercel** (JavaScript + Vite) |

---

## 3. Estructura del Repositorio (Monorepo)
Todas las carpetas del proyecto usan **minúsculas** para garantizar compatibilidad con Linux, Docker, Ubuntu (EC2), Vercel y AWS Amplify:

```text
/
├── AGENTS.md                 # Reglas globales, arquitectura y coordinación
├── CONTRATOS_API.md          # Contratos JSON exactos Frontend <-> Backend
├── ENTREGABLES_VIDEOS.md     # Registro histórico de los videos ya creados (cerrado)
├── docker-compose.yml        # Entorno local (PostGIS 16 + FastAPI)
├── docker-compose.prod.yml   # Producción EC2 + RDS (solo backend, puerto 127.0.0.1)
├── vercel.json               # Build del frontend en Vercel (monorepo)
├── .nvmrc                    # Node 22 para Vercel y desarrollo local
├── .env.example              # Plantilla de variables de entorno
├── .gitignore
├── database/                 # Responsable principal: Ryoko
│   ├── DB.md                 # Esquema PostgreSQL/PostGIS y guía AWS RDS
│   ├── init.sql              # Extensiones, tablas, índices, restricciones y triggers
│   ├── seed.sql              # Roles, admin inicial y umbrales para los 6 contaminantes
│   ├── seed_demo.sql         # Datos de demostración opcionales (solo volumen local nuevo)
│   └── sample_data/          # CSV/Excel y puntos de prueba para demos y tests
├── backend/                  # Responsables: Ryoko (Módulo A) y Nafate (Módulo B)
│   ├── BACKEND.md            # Especificación FastAPI + Nginx/SSL en EC2
│   ├── Dockerfile
│   ├── .dockerignore         # Excluye .env, tests y datos pesados de la imagen
│   ├── requirements.txt
│   ├── nginx/                # Plantilla de proxy inverso HTTPS (Nginx + Certbot)
│   ├── app/
│   │   ├── main.py           # Inicialización FastAPI, CORS y montaje de router v1
│   │   ├── core/             # Config, conexión DB async, seguridad JWT y RBAC
│   │   ├── models/           # Modelos SQLAlchemy + GeoAlchemy2 (1:1 con init.sql)
│   │   ├── schemas/          # Esquemas Pydantic v2 (1:1 con CONTRATOS_API.md)
│   │   ├── api/v1/           # router.py + endpoints separados por dueño
│   │   │   └── endpoints/    # auth, usuarios, estaciones, mediciones, umbrales, geografia, dem, interpolacion, analitica
│   │   └── services/         # Lógica de negocio (ingesta, conversión unidades, DEM heightmap, IDW, Kriging, analítica)
│   └── tests/                # Pruebas unitarias y de precisión matemática
└── frontend/                 # Responsable principal: Sebas
    ├── FRONTEND.md           # Especificación JavaScript + Leaflet + Three.js + Vercel
    ├── index.html            # Shell: panel de controles, mapa 2D, visor 3D y modal de gestión
    ├── amplify.yml           # Build alternativo para AWS Amplify (Vercel usa vercel.json)
    ├── .nvmrc                # Node 22 (Vite 8 lo requiere)
    ├── .env.example          # VITE_API_URL de ejemplo
    ├── package.json
    ├── vite.config.js        # Configuración de Vite (base relativa y salida dist/)
    ├── mock-api/             # API simulada para desarrollo sin Docker ni PostgreSQL
    ├── public/ejemplos/      # DEM de ejemplo en ESRI ASCII
    ├── src/
    │   ├── main.js           # Arranque, estado global, carga API/demo y eventos
    │   ├── api.js            # Cliente fetch con JWT, CRUD, analítica y DEM
    │   ├── map.js            # Leaflet: capas, zonas y editor de vértices
    │   ├── viewer3d.js       # Three.js: terreno, superficie interpolada y estaciones
    │   ├── terrain.js        # Parseo de DEM (.asc, CSV, GeoTIFF)
    │   ├── interpolation.js  # IDW local, malla→canvas y mapa de calor
    │   ├── colors.js         # Umbrales, unidades, niveles y leyenda
    │   ├── demo.js           # Datos de demostración
    │   ├── analytics.js      # Series temporales, dispersión y Pearson
    │   ├── gestion.js        # Modal CRUD por rol (estaciones, mediciones, zonas, analítica, usuarios)
    │   ├── report.js         # Reportes PDF/PNG
    │   └── style.css         # Tema visual y responsive
    └── tests/core.test.mjs   # Pruebas con node:test
```

---

## 4. Reglas Estrictas de Ingeniería y Precisión Matemática

1. **Precisión Numérica:**
   * En PostgreSQL, usar `NUMERIC(12, 6)` para concentraciones y variables meteorológicas; nunca usar `FLOAT` o `REAL` para almacenar mediciones crudas.
   * En Python, utilizar `numpy.float64` para cálculos matriciales de interpolación espacial (IDW y Kriging) y validar tipos estrictos con Pydantic v2.
2. **Estándar Geoespacial (SRID 4326):**
   * Todas las coordenadas deben almacenarse y transmitirse en el sistema de referencia **WGS 84 (`EPSG:4326`)**.
   * Validar siempre rangos geográficos: latitud $\in [-90, 90]$, longitud $\in [-180, 180]$ y elevación en metros sobre el nivel del mar ($\text{m.s.n.m.}$ entre `-500` y `9000`).
3. **Distinción Obligatoria: Dato Medido vs. Dato Estimado:**
   * Todo endpoint y componente visual que devuelva resultados de interpolación espacial (`IDW` o `Kriging`) debe etiquetar explícitamente los registros como `"tipo_dato": "estimado"`, diferenciándolos visual y estructuralmente de las lecturas reales de estación (`"tipo_dato": "medido"`).
4. **Control de Acceso Basado en Roles (RBAC):**
   * Existen exactamente 4 perfiles en minúsculas (`snake_case`): `administrador`, `tecnico_ambiental`, `analista_ambiental`, `usuario_consulta`.
   * Ningún endpoint de escritura (`POST`, `PUT`, `PATCH`, `DELETE`) ni de datos sensibles debe quedar público sin validación de token JWT y verificación de rol.
5. **Renderizado 3D Eficiente (Terrarium PNG Heightmap):**
   * El backend procesa archivos DEM (`.tif` / `.asc`) con `rasterio` y genera una imagen PNG compacta codificada en **Mapzen Terrarium RGB** (`GET /api/v1/dem/{id}/heightmap.png`) más una textura hipsométrica opcional (`texture.png`), acompañada de `bounds: [west, south, east, north]`.
   * El frontend renderiza el relieve con **Three.js** (`frontend/src/viewer3d.js`): descarga el heightmap, decodifica las elevaciones con `elevation_decoder`, construye una malla y aplica la superficie interpolada como textura. Se evita transferir mallas JSON masivas por red.
6. **Seguridad de Producción y Mixed Content (HTTPS Obligatorio):**
   * Vercel sirve el frontend bajo `https://`. Queda estrictamente prohibido apuntar `VITE_API_URL` en producción a una URL `http://` sin TLS.
   * El backend en AWS EC2 debe exponerse detrás de **Nginx + Let's Encrypt (Certbot)** por puerto `443` (`https://`), con un dominio público alcanzable desde Vercel (una IP privada o de Tailscale no es accesible desde Internet).
7. **Consistencia de Unidades:**
   * Material particulado ($\text{PM}_{2.5}$, $\text{PM}_{10}$): siempre $\mu\text{g/m}^3$ (`ug/m3`).
   * Gases ($\text{NO}_2$, $\text{SO}_2$, $\text{CO}$, $\text{O}_3$): `ug/m3` o `ppm` (especificado explícitamente en `unidad`). Los servicios de ingesta, umbralización e interpolación deben normalizar unidades a la unidad canónica configurada en `umbrales_configuracion` antes de comparar o interpolar.
   * Temperatura: $^\circ\text{C}$.
   * Velocidad del viento: `m/s` o `km/h`.
   * Dirección del viento: grados sexagesimales ($[0, 360]$) y punto cardinal derivado (`N`, `NE`, `E`, `SE`, `S`, `SO`, `O`, `NO`).

---

## 5. Contratos y Flujo de Trabajo en Equipo (Git)

* **Formato de Respuesta API:** Todas las respuestas JSON deben seguir exactamente [CONTRATOS_API.md](CONTRATOS_API.md). Las fechas se serializan en ISO 8601 UTC (`YYYY-MM-DDTHH:mm:ssZ`).
* **Propiedad de Archivos Compartidos:**
  * `database/init.sql`, `database/seed.sql` y `backend/app/core/security.py`: solo los modifica **Ryoko** (o con aprobación de Ryoko).
  * `backend/app/main.py` y `backend/app/api/v1/router.py`: se mantienen modulares importando routers individuales para evitar conflictos de fusión entre **Ryoko** y **Nafate**.
* **Ramas de Git:**
  * `main`: código estable listo para despliegue en AWS.
  * `dev`: rama de integración del equipo.
  * Ramas por integrante: `feat/ryoko-*`, `feat/nafate-*`, `feat/sebas-*`. Ningún agente debe hacer *force-push* sobre `main`.

---

## 6. Instrucciones para los Agentes de IA
* Antes de modificar o crear archivos, lee primero `AGENTS.md`, [CONTRATOS_API.md](CONTRATOS_API.md) y el `.md` de tu módulo (`database/DB.md`, `backend/BACKEND.md` o `frontend/FRONTEND.md`).
* Nunca modifiques nombres de tablas o columnas en `database/init.sql` sin actualizar simultáneamente `database/DB.md`, `backend/app/models/` y `backend/app/schemas/`.
* Todo código generado en backend debe incluir manejo explícito de errores HTTP (`400`, `401`, `403`, `404`, `409`, `422`) con mensajes claros en español bajo el formato `{"detail": "Mensaje descriptivo en español"}`.

---

## 7. Estado de los Videos de Entrega (Cerrado)
* Los videos de **Marketing**, **Diseño/Código/Implementación** y **Despliegue en AWS** ya fueron creados.
* El tema de los videos está **cerrado**: no se grabarán, reeditarán ni modificarán, y no forma parte del trabajo pendiente del equipo ni de los agentes de IA.
* [ENTREGABLES_VIDEOS.md](ENTREGABLES_VIDEOS.md) se conserva únicamente como **registro histórico** de los videos creados.
* Cualquier cambio futuro en el código o en la documentación no implica rehacer los videos.
