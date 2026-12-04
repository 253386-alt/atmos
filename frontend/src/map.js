// Mapa interactivo 2D (RF-01.4, RF-03.7, RF-06.3/6.4, RF-07.4).
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { colorDe, cssColor, UNIDADES, nivelInfo, fmtNumero, normalizarContaminante } from './colors.js';

export class Mapa {
  constructor(el) {
    this.map = L.map(el, {
      preferCanvas: true,
      zoomControl: false,
      attributionControl: true,
    }).setView([16.737, -92.637], 13);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap',
      crossOrigin: 'anonymous',
      maxZoom: 19,
    }).addTo(this.map);

    L.control.zoom({ position: 'bottomright' }).addTo(this.map);
    L.control.scale({ position: 'bottomleft', imperial: false }).addTo(this.map);

    // Panes para que las estaciones queden siempre por encima de las capas raster.
    this.map.createPane('zonasPane');
    this.map.getPane('zonasPane').style.zIndex = 370;
    this.map.createPane('interpPane');
    this.map.getPane('interpPane').style.zIndex = 380;
    this.map.createPane('calorPane');
    this.map.getPane('calorPane').style.zIndex = 390;

    // Orden de capas: zonas -> interpolación -> calor -> puntos -> estaciones -> críticos
    this.capaZonas = L.layerGroup().addTo(this.map);
    this.capaInterp = L.layerGroup().addTo(this.map);
    this.capaCalor = L.layerGroup().addTo(this.map);
    this.capaPuntos = L.layerGroup().addTo(this.map);
    this.capaEst = L.layerGroup().addTo(this.map);
    this.capaCriticos = L.layerGroup().addTo(this.map);
  }

  ajustar(bbox) {
    const [w, s, e, n] = bbox;
    if (![w, s, e, n].every(Number.isFinite)) return;
    this.map.fitBounds([[s, w], [n, e]], { padding: [24, 24] });
  }

  invalidar() {
    setTimeout(() => this.map.invalidateSize(), 60);
  }

  setEstaciones(estaciones, cont, valores) {
    this.capaEst.clearLayers();
    const c = normalizarContaminante(cont);
    for (const e of (estaciones || [])) {
      const v = valores?.[e.id];
      const tiene = Number.isFinite(Number(v));
      const col = tiene ? colorDe(c, v) : [150, 156, 160];
      const nivel = nivelInfo(c, v);
      const unidad = UNIDADES[c] || '';
      const m = L.circleMarker([e.lat, e.lon], {
        radius: 9,
        color: '#14262b',
        weight: 2.5,
        fillColor: cssColor(col),
        fillOpacity: 1,
      });
      m.bindPopup(
        `<div class="popup-estacion">
          <strong>${e.codigo} · ${e.nombre}</strong>
          <div class="popup-sub">${e.ubicacion || 'Sin ubicación'} · ${fmtNumero(e.elevacion, 0)} m s.n.m.</div>
          ${tiene
            ? `<div class="popup-valor">${c}: <b>${fmtNumero(v, 2)}</b> ${unidad}</div>
               <div class="popup-nivel" style="color:${cssColor(col)}">${nivel.nombre}</div>
               <div class="popup-tipo">Medición real</div>`
            : '<div class="popup-valor">Sin dato para esta fecha</div>'}
        </div>`,
      );
      m.bindTooltip(
        tiene ? `${e.codigo} · ${fmtNumero(v, 1)} ${unidad}` : `${e.codigo} · sin dato`,
        { direction: 'top', offset: [0, -8], opacity: 0.95 },
      );
      m.addTo(this.capaEst);
    }
    this.capaEst.eachLayer((l) => l.bringToFront?.());
  }

  setPuntos(puntos, visible = true) {
    this.capaPuntos.clearLayers();
    if (!visible) return;
    for (const p of (puntos || [])) {
      const m = L.circleMarker([p.lat, p.lon], {
        radius: 5,
        color: '#1d4ed8',
        weight: 2,
        fillColor: '#3b82f6',
        fillOpacity: 0.9,
      });
      m.bindPopup(
        `<div class="popup-estacion"><strong>${p.nombre}</strong>
         <div class="popup-sub">${p.descripcion || 'Punto geográfico'}</div>
         <div class="popup-sub">${fmtNumero(p.elevacion, 0)} m s.n.m.</div></div>`,
      );
      m.bindTooltip(p.nombre, { direction: 'top', offset: [0, -6] });
      m.addTo(this.capaPuntos);
    }
  }

  setZonas(zonas, visible = true) {
    this.capaZonas.clearLayers();
    if (!visible) return;
    for (const z of (zonas || [])) {
      let geojson = z.poligono_geojson;
      if (typeof geojson === 'string') {
        try { geojson = JSON.parse(geojson); } catch { continue; }
      }
      if (!geojson) continue;
      const capa = L.geoJSON(geojson, {
        pane: 'zonasPane',
        style: {
          color: '#2563eb',
          weight: 2,
          dashArray: '7 5',
          fillColor: '#3b82f6',
          fillOpacity: 0.06,
        },
      });
      capa.bindPopup(
        `<div class="popup-estacion"><strong>${z.nombre}</strong>
         <div class="popup-sub">${z.descripcion || 'Zona de estudio'}</div>
         ${z.area_km2 != null ? `<div class="popup-sub">Área: ${fmtNumero(z.area_km2, 1)} km²</div>` : ''}</div>`,
      );
      capa.addTo(this.capaZonas);
    }
  }

  setCriticos(puntos, visible = true, cont = 'PM2.5') {
    this.capaCriticos.clearLayers();
    if (!visible) return;
    const c = normalizarContaminante(cont);
    const unidad = UNIDADES[c] || '';
    for (const p of (puntos || [])) {
      const lat = Number(p.latitud ?? p.lat);
      const lon = Number(p.longitud ?? p.lon);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
      const icon = L.divIcon({
        className: 'marcador-critico',
        html: '<span></span>',
        iconSize: [18, 18],
        iconAnchor: [9, 9],
      });
      // El halo crítico es decorativo: no debe bloquear el clic de la estación.
      const m = L.marker([lat, lon], { icon, keyboard: false, interactive: false });
      m.bindPopup(
        `<div class="popup-estacion"><strong>Punto crítico</strong>
         <div class="popup-valor">${c}: <b>${fmtNumero(p.valor, 2)}</b> ${unidad}</div>
         <div class="popup-tipo">${p.referencia || 'Superficie estimada'} · ${p.nivel_alerta || 'CRÍTICO'}</div></div>`,
      );
      m.addTo(this.capaCriticos);
    }
  }

  _imagen(actual, canvas, bbox, visible, pane = 'interpPane') {
    if (actual) {
      this.map.removeLayer(actual);
      actual = null;
    }
    if (!canvas || !visible || !bbox) return null;
    const [w, s, e, n] = bbox;
    if (![w, s, e, n].every(Number.isFinite)) return null;
    const img = L.imageOverlay(canvas.toDataURL(), [[s, w], [n, e]], {
      opacity: 1,
      interactive: false,
      pane,
    }).addTo(this.map);
    return img;
  }

  setInterpolado(canvas, bbox, visible) {
    this.imgInterp = this._imagen(this.imgInterp, canvas, bbox, visible);
  }

  setCalor(canvas, bbox, visible) {
    this.imgCalor = this._imagen(this.imgCalor, canvas, bbox, visible, 'calorPane');
  }
}
