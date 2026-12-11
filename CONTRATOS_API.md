# CONTRATOS_API.md — Contratos de Integración Backend ↔ Frontend

Este documento define las rutas, permisos RBAC y formatos JSON exactos entre **FastAPI (`backend/`)** y el **frontend JavaScript vanilla + Vite (`frontend/`)**.
Prefijo base: `/api/v1` · Fechas: ISO 8601 UTC (`YYYY-MM-DDTHH:mm:ssZ`) · SRID: `EPSG:4326`.

---

## 1. Matriz de Permisos RBAC

| Recurso / Acción | `administrador` | `tecnico_ambiental` | `analista_ambiental` | `usuario_consulta` |
| :--- | :---: | :---: | :---: | :---: |
| Login / Perfil / Cerrar sesión | ✅ | ✅ | ✅ | ✅ |
| CRUD Usuarios y Umbrales | ✅ | ❌ | ❌ | ❌ |
| Consultar Estaciones / Historial | ✅ | ✅ | ✅ | ✅ |
| Crear / Editar / Activar Estaciones | ✅ | ✅ | ❌ | ❌ |
| Registrar / Editar / Importar Mediciones | ✅ | ✅ | ❌ | ❌ |
| Consultar Mediciones y Meteorología | ✅ | ✅ | ✅ | ✅ |
| CRUD Zonas, Puntos Geo y Subir DEM | ✅ | Parcial (solo puntos) | ✅ | ❌ |
| Ejecutar Interpolación y Analítica | ✅ | ✅ | ✅ | ✅ |
| Exportar Mapas y Reportes PDF | ✅ | ✅ | ✅ | ✅ |

---

## 2. Formato Estándar de Errores HTTP
```json
{
  "detail": "Mensaje descriptivo en español indicando el error."
}
```
Códigos obligatorios: `400` (archivo/parámetro inválido), `401` (no autenticado/token expirado), `403` (rol sin permiso), `404` (recurso inexistente), `409` (duplicado de código, email o timestamp), `422` (validación Pydantic o menos de 3 estaciones para interpolar).

---

## 3. Contratos por Módulo

### 3.1 Autenticación y Usuarios (`RF-10` — Ryoko)

- **`POST /api/v1/auth/login`**
  - Request: `{"email": "admin@atmosmap.org", "password": "..."}`
  - Response `200`:
    ```json
    {
      "access_token": "eyJhbGciOi...",
      "token_type": "bearer",
      "usuario": {
        "id": "uuid",
        "nombre_completo": "Administrador AtmosMap",
        "email": "admin@atmosmap.org",
        "rol": "administrador",
        "activo": true
      }
    }
    ```
- **`GET /api/v1/auth/me`** -> Devuelve el objeto `usuario`.
- **`POST /api/v1/auth/logout`** -> `{"detail": "Sesión cerrada correctamente."}`.
- **`PATCH /api/v1/auth/cambiar-password`** -> Request: `{"password_actual": "...", "password_nuevo": "..."}`.
- **`GET /api/v1/usuarios`** (`administrador`) -> Lista de objetos `usuario` + `creado_en`.
- **`POST /api/v1/usuarios`** (`administrador`) -> Request: `{"nombre_completo", "email", "password", "rol"}`.
- **`PATCH /api/v1/usuarios/{id}`** (`administrador`) -> Request parcial: `{"nombre_completo?", "email?", "rol?", "activo?", "password?"}`.
- **`DELETE /api/v1/usuarios/{id}`** (`administrador`) -> Desactiva (`activo: false`).

### 3.2 Estaciones (`RF-03` — Ryoko)

- **`GET /api/v1/estaciones?activa=true&zona_id=...`**
  - Response `200`:
    ```json
    [
      {
        "id": "uuid",
        "codigo": "EST-01",
        "nombre": "Estación Centro",
        "descripcion": "Zona urbana céntrica",
        "ubicacion_texto": "Centro Histórico",
        "latitud": 19.432608,
        "longitud": -99.133209,
        "elevacion_msnm": 2240.50,
        "zona_id": "uuid-o-null",
        "activa": true,
        "creado_en": "2026-11-27T12:00:00Z",
        "actualizado_en": "2026-11-27T12:00:00Z"
      }
    ]
    ```
- **`GET /api/v1/estaciones/{id}`**, **`POST /api/v1/estaciones`**, **`PUT /api/v1/estaciones/{id}`**
- **`PATCH /api/v1/estaciones/{id}/estado`** -> Request: `{"activa": false, "detalle": "Mantenimiento de sensor"}`.
- **`GET /api/v1/estaciones/{id}/historial`** -> Devuelve `{"estacion": {...}, "eventos": [...], "ultimas_contaminantes": [...], "ultimas_meteorologia": [...]}`.

### 3.3 Mediciones y Umbrales (`RF-04`, `RF-05` — Ryoko)

- **`GET /api/v1/mediciones/contaminantes?estacion_id=&contaminante=&fecha_inicio=&fecha_fin=&limit=100&offset=0`**
  - Cada registro incluye `"tipo_dato": "medido"`.
- **`POST /api/v1/mediciones/contaminantes`**
  - Request:
    ```json
    {
      "estacion_id": "uuid",
      "fecha_hora": "2026-11-27T14:00:00Z",
      "contaminante": "PM2.5",
      "valor": 28.450000,
      "unidad": "ug/m3"
    }
    ```
- **`PATCH /api/v1/mediciones/contaminantes/{id}`** / **`DELETE /api/v1/mediciones/contaminantes/{id}`**
- **`POST /api/v1/mediciones/importar`** (`multipart/form-data`, campo `file` `.csv/.xlsx/.xls`)
  - Columnas esperadas: `codigo_estacion`, `fecha_hora`, `contaminante`, `valor`, `unidad`.
  - Response `200`:
    ```json
    {
      "insertados": 120,
      "errores": [
        {"fila": 14, "motivo": "Valor 1500.0 fuera del rango válido [0, 1000] para PM2.5."}
      ]
    }
    ```
- **`GET /api/v1/mediciones/meteorologia`**, **`POST /api/v1/mediciones/meteorologia`**, **`PATCH /api/v1/mediciones/meteorologia/{id}`**, **`DELETE /api/v1/mediciones/meteorologia/{id}`**
  - Request `POST`:
    ```json
    {
      "estacion_id": "uuid",
      "fecha_hora": "2026-11-27T14:00:00Z",
      "temperatura_c": 22.5,
      "velocidad_viento": 3.4,
      "unidad_viento": "m/s",
      "direccion_viento_grados": 45.0,
      "direccion_cardinal": "NE"
    }
    ```
- **`GET /api/v1/umbrales`** / **`PATCH /api/v1/umbrales/{contaminante}`**

### 3.4 Geografía y DEM (`RF-01`, `RF-02` — Nafate)

- **`GET /api/v1/zonas`**, **`POST /api/v1/zonas`**, **`PUT /api/v1/zonas/{id}`**, **`DELETE /api/v1/zonas/{id}`**
  - Request `POST`:
    ```json
    {
      "nombre": "Valle Central",
      "descripcion": "Área metropolitana",
      "poligono_geojson": {
        "type": "Polygon",
        "coordinates": [[[-99.25, 19.30], [-99.05, 19.30], [-99.05, 19.50], [-99.25, 19.50], [-99.25, 19.30]]]
      }
    }
    ```
- **`GET /api/v1/puntos-geograficos`**, **`POST /api/v1/puntos-geograficos`**, **`POST /api/v1/puntos-geograficos/importar`**, **`PATCH/DELETE /api/v1/puntos-geograficos/{id}`**
- **`GET /api/v1/dem`** -> Lista modelos DEM:
  ```json
  [
    {
      "id": "uuid",
      "nombre": "DEM Valle 30m",
      "zona_id": "uuid-o-null",
      "formato": "GeoTIFF",
      "resolucion_metros": 30.0,
      "elevacion_min_msnm": 2180.0,
      "elevacion_max_msnm": 3120.5,
      "bounds": [-99.25, 19.30, -99.05, 19.50],
      "heightmap_url": "/api/v1/dem/uuid/heightmap.png",
      "texture_url": "/api/v1/dem/uuid/texture.png",
      "elevation_decoder": {
        "rScaler": 256,
        "gScaler": 1,
        "bScaler": 0.00390625,
        "offset": -32768
      }
    }
  ]
  ```
- **`POST /api/v1/dem/subir`** (`multipart/form-data`: `file` `.tif/.asc`, `nombre`, `zona_id?`)
- **`GET /api/v1/dem/{id}/heightmap.png`** -> Imagen PNG RGB (Terrarium) consumida por el visor 3D en Three.js (`frontend/src/viewer3d.js`).
- **`GET /api/v1/dem/{id}/texture.png`** -> Imagen PNG hipsométrica del relieve (opcional; `texture_url` puede ser `null` si no se generó).
- **`DELETE /api/v1/dem/{id}`**

### 3.5 Interpolación Espacial y Analítica (`RF-06`, `RF-07`, `RF-08` — Nafate)

- **`POST /api/v1/mapas/interpolar`**
  - Request:
    ```json
    {
      "contaminante": "PM2.5",
      "fecha_hora": "2026-11-27T14:00:00Z",
      "tolerancia_minutos": 30,
      "metodo": "kriging",
      "modelo_variograma": "spherical",
      "potencia_idw": 2.0,
      "resolucion_malla": 40,
      "zona_id": null
    }
    ```
  - Response `200`:
    ```json
    {
      "contaminante": "PM2.5",
      "unidad": "ug/m3",
      "metodo": "kriging",
      "fecha_hora": "2026-11-27T14:00:00Z",
      "bbox": [-99.25, 19.30, -99.05, 19.50],
      "cell_size_deg": 0.005,
      "umbrales": {
        "nivel_moderado": 12.0,
        "nivel_alto": 35.5,
        "nivel_critico": 55.5
      },
      "mediciones_reales": [
        {
          "tipo_dato": "medido",
          "estacion_id": "uuid",
          "codigo": "EST-01",
          "nombre": "Estación Centro",
          "longitud": -99.133209,
          "latitud": 19.432608,
          "elevacion_msnm": 2240.5,
          "valor": 42.15,
          "nivel_alerta": "ALTO",
          "color_hex": "#FF7E00"
        }
      ],
      "superficie_interpolada": [
        {
          "tipo_dato": "estimado",
          "longitud": -99.20,
          "latitud": 19.35,
          "elevacion_msnm": 2240.0,
          "valor": 36.8421,
          "varianza": 4.12,
          "nivel_alerta": "ALTO",
          "color_hex": "#FF7E00"
        }
      ]
    }
    ```
- **`GET /api/v1/analitica/zonas-criticas?contaminante=PM2.5&fecha_inicio=...&fecha_fin=...&zona_id=...`**
  - Response `200`:
    ```json
    {
      "contaminante": "PM2.5",
      "unidad": "ug/m3",
      "estadisticas": {
        "minimo": 8.2,
        "maximo": 78.4,
        "promedio": 31.6,
        "desviacion_estandar": 14.3,
        "total_mediciones": 48
      },
      "ranking_estaciones": [
        {"estacion_id": "uuid", "codigo": "EST-03", "nombre": "Norte Industrial", "promedio": 59.1, "maximo": 78.4, "nivel_alerta": "CRITICO"}
      ],
      "puntos_criticos": [
        {"tipo_dato": "medido", "longitud": -99.14, "latitud": 19.48, "valor": 78.4, "nivel_alerta": "CRITICO", "referencia": "EST-03"}
      ]
    }
    ```
- **`GET /api/v1/analitica/comparar?contaminante=PM2.5&granularidad=dia&fechas=2026-11-20,2026-11-27&estacion_id=...`**
  - Response `200`:
    ```json
    {
      "contaminante": "PM2.5",
      "unidad": "ug/m3",
      "granularidad": "dia",
      "series": [
        {
          "periodo": "2026-11-20T00:00:00Z",
          "promedio": 24.5,
          "minimo": 12.0,
          "maximo": 39.8,
          "cantidad": 24
        },
        {
          "periodo": "2026-11-27T00:00:00Z",
          "promedio": 36.75,
          "minimo": 18.2,
          "maximo": 58.0,
          "cantidad": 24
        }
      ],
      "variacion_porcentual": 50.0
    }
    ```
- **`GET /api/v1/analitica/correlacion-meteo?contaminante=PM2.5&estacion_id=...&fecha_inicio=...&fecha_fin=...`**
  - Response `200`: Lista de registros alineados temporalmente con `fecha_hora`, `estacion_nombre`, `valor_contaminante`, `unidad`, `temperatura_c`, `velocidad_viento`, `unidad_viento`, `direccion_viento_grados`, `direccion_cardinal`.
