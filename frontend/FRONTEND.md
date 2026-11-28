# FRONTEND.md — Interfaz Web, Modelado 3D y Reportes (React + Deck.gl)

**Responsable:** Sebas  
**Requerimientos cubiertos:** `RF-01.4/01.5`, `RF-02`, `RF-03.7`, `RF-04.9` (edición), `RF-05.7` (visualización), `RF-06` (visualización/exportación), `RF-07.4/07.7`, `RF-09`  
**Servicio de Despliegue:** AWS Amplify conectado al repositorio GitHub  
**Contratos JSON:** Ver [../CONTRATOS_API.md](../CONTRATOS_API.md).

---

## 1. Stack Tecnológico y Dependencias (`package.json`)
* **Core:** `react`, `react-dom`, `typescript`, `vite`
* **Estilos e Iconos:** `tailwindcss`, `lucide-react`
* **Estado y Peticiones:** `zustand`, `@tanstack/react-query`, `axios`
* **Mapas y Renderizado 3D:** `maplibre-gl`, `react-map-gl`, `@deck.gl/core`, `@deck.gl/react`, `@deck.gl/layers`, `@deck.gl/geo-layers`, `@deck.gl/aggregation-layers`
* **Dibujo de Polígonos (`RF-01.5`):** `@mapbox/mapbox-gl-draw` (compatible con MapLibre GL) o editor interactivo de vértices sobre `EditableGeoJsonLayer`
* **Gráficas y Exportación:** `recharts`, `jspdf`, `jspdf-autotable`, `html2canvas`

---

## 2. Arquitectura de Carpetas (`frontend/src/`)
```text
frontend/src/
├── api/
│   ├── client.ts                 # Instancia Axios con interceptor JWT (VITE_API_URL en HTTPS)
│   ├── authApi.ts                # Login, perfil, logout y gestión de usuarios
│   ├── estacionesApi.ts          # CRUD estaciones, historial, mediciones y umbrales
│   └── geoespacialApi.ts         # Zonas, puntos geo, DEM, interpolación IDW/Kriging y analítica
├── store/
│   └── useAppStore.ts            # Sesión JWT, rol, contaminante activo, fecha, DEM activo, 2D/3D
├── components/
│   ├── layout/                   # Navbar, Sidebar dinámico por rol, ProtectedRoute
│   ├── map3d/
│   │   ├── VisorTerreno3D.tsx    # Escena MapLibre + Deck.gl con TerrainLayer (PNG + bounds)
│   │   ├── EditorPoligonoZona.tsx# Herramienta para delimitar/editar zonas de estudio (RF-01.5)
│   │   ├── LeyendaMapa.tsx       # Escala de colores + distinción visual Medido vs. Estimado
│   │   └── ControlesMapa.tsx     # Contaminante, fecha/hora, IDW vs. Kriging, exageración Z, 2D/3D
│   ├── forms/
│   │   ├── FormEstacion.tsx      # Registro/edición de estación con selector de punto en mapa
│   │   ├── FormMedicion.tsx      # Captura manual y edición/corrección de contaminantes y meteo
│   │   └── ImportadorArchivo.tsx # Carga CSV/Excel (mediciones/puntos) y DEM (.tif/.asc)
│   ├── analytics/
│   │   ├── PanelZonasCriticas.tsx # KPIs (mín, máx, promedio), ranking estaciones y alertas
│   │   ├── GraficaComparativa.tsx # Comparación temporal entre fechas (Recharts)
│   │   └── GraficaCorrelacionMeteo.tsx # Relación temperatura/viento vs. concentración (RF-05.7)
│   └── reports/
│       └── ExportadorReporte.tsx  # PNG del mapa 3D y PDFs (contaminante, estación, zonas críticas)
└── pages/
    ├── LoginPage.tsx
    ├── DashboardMapaPage.tsx     # Vista principal 2D/3D + interpolación + zonas de estudio
    ├── EstacionesPage.tsx        # CRUD estaciones e historial
    ├── CargaDatosPage.tsx        # Formularios, corrección de registros e importación masiva
    ├── AnaliticaPage.tsx         # Comparativas, correlación meteorológica y reportes PDF
    └── UsuariosPage.tsx          # Gestión de usuarios y umbrales configurables (Admin)
```

---

## 3. Reglas de Visualización Geoespacial y 3D (`RF-02`, `RF-06`)

### 3.1 Renderizado 3D del Terreno con `TerrainLayer` (`VisorTerreno3D.tsx`)
1. Combinar `MapLibre GL JS` con `DeckGL` (`controller={true}`) habilitando rotación (`bearing`), inclinación (`pitch` de `0°` a `75°`), zoom y desplazamiento fluido.
2. **Carga de DEM (`RF-02.1` – `RF-02.5`):**
   * Al seleccionar un DEM de `GET /api/v1/dem`, usar `TerrainLayer` en **modo imagen única** con las URLs entregadas por el backend:
     ```ts
     new TerrainLayer({
       id: `dem-${dem.id}`,
       elevationData: `${API_ORIGIN}${dem.heightmap_url}`,
       texture: dem.texture_url ? `${API_ORIGIN}${dem.texture_url}` : undefined,
       bounds: dem.bounds, // [minLon, minLat, maxLon, maxLat]
       elevationDecoder: {
         rScaler: 256 * exageracionZ,
         gScaler: 1 * exageracionZ,
         bScaler: (1 / 256) * exageracionZ,
         offset: -32768 * exageracionZ,
       },
     })
     ```
   * Cuando `exageracionZ` ($1\times$ a $3\times$) cambia, multiplicar también `elevacion_msnm * exageracionZ` en la posición `Z` de las estaciones y celdas interpoladas para que permanezcan exactamente apoyadas sobre la superficie 3D.

### 3.2 Capas Superpuestas y Distinción Medido vs. Estimado (`RF-06.3` – `RF-06.8`)
1. **Capa de Interpolación (`GridCellLayer` o `PolygonLayer` con elevación):**
   * Pinta `"superficie_interpolada"` (`"tipo_dato": "estimado"`) con el `color_hex` del umbral y opacidad `0.60` para dejar ver el relieve debajo.
2. **Capa de Mapas de Calor (`HeatmapLayer` — `RF-07.4`):**
   * Activable/desactivable para resaltar focos críticos sobre el mapa 2D/3D.
3. **Capa de Estaciones (`ColumnLayer` / `ScatterplotLayer` — `RF-02.6`, `RF-03.7`):**
   * Dibuja `"mediciones_reales"` (`"tipo_dato": "medido"`) con marcadores sólidos de borde blanco de alto contraste, `Tooltip` detallado (`valor`, `unidad`, `tipo_dato: "MEDIDO"`, estación) y etiqueta clara.
   * `LeyendaMapa.tsx` debe mostrar explícitamente la diferencia entre **Dato Medido (estación real)** y **Dato Estimado (superficie IDW/Kriging)**.

---

## 4. Vistas por Perfil de Usuario (`RF-10.3`)
El menú lateral se adapta dinámicamente al `rol` del JWT:
* **`administrador`:** Acceso total (Mapa 3D/Zonas, Estaciones, Carga/Edición de Datos, Analítica/Reportes, Usuarios y Umbrales).
* **`tecnico_ambiental`:** Mapa 3D, Estaciones (crear/editar/activar), Carga y Corrección de Mediciones (`RF-04.9`).
* **`analista_ambiental`:** Mapa 3D (delimitar zonas `RF-01.5`, subir DEM, ejecutar IDW/Kriging), Analítica Temporal, Correlación Meteo y Reportes PDF.
* **`usuario_consulta`:** Solo lectura de Mapas 2D/3D, KPIs de Zonas Críticas y descarga de Reportes.

---

## 5. Exportación de Mapas y Reportes (`RF-06.9`, `RF-07.7`, `RF-09`)
* **Exportar Mapa PNG:** Activar `preserveDrawingBuffer: true` tanto en el mapa WebGL de MapLibre (`mapOptions`) como en `DeckGL` (`glOptions: { preserveDrawingBuffer: true }`) para evitar capturas en blanco con `canvas.toDataURL('image/png')`.
* **Exportar Reportes PDF (`jsPDF` + `jspdf-autotable`):**
  1. **Por Contaminante (`RF-09.1`):** encabezado con filtros, captura PNG del mapa 3D/2D, resumen estadístico y tabla de estaciones/estimaciones.
  2. **Por Estación (`RF-09.2`):** ficha técnica (código, coordenadas, elevación), gráfica temporal (`html2canvas`) y tabla de contaminantes + meteorología.
  3. **Zonas de Mayor Concentración (`RF-07.7`):** ranking de estaciones más contaminadas, puntos críticos que superan `nivel_critico` y tabla clasificada por umbral.

---

## 6. Guía de Despliegue en AWS Amplify (Para Sebas — Video de Despliegue)
1. Confirmar que la rama `main` en GitHub tiene la carpeta `frontend/`.
2. En **AWS Amplify** $\rightarrow$ *Create new app* $\rightarrow$ conectar el repositorio `RyuheiRG/AtmosMap`, rama `main`.
3. Configurar *Monorepo root directory*: `frontend`, comando de build `npm run build`, carpeta de artefactos `dist`.
4. Configurar **Rewrite/Redirect rule** en Amplify para SPA React (`</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>` $\rightarrow$ `/index.html`, código `200`).
5. En **Environment variables**, definir `VITE_API_URL` con la URL **HTTPS** de Nginx/Let's Encrypt de Nafate (ej. `https://atmosmap-api.duckdns.org/api/v1`).
6. Desplegar y probar en vivo: login, renderizado 3D del DEM, interpolación IDW/Kriging y descarga de un reporte PDF.
