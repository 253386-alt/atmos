// Servidor mock de la API AtmosMap (/api/v1) para probar la integración sin backend.
// Réplica de los endpoints y campos reales del repositorio RyuheiRG/AtmosMap.
// Uso:  node mock-api/server.mjs        (puerto 5055 por defecto)
//       MOCK_PORT=5056 node mock-api/server.mjs
// Solo requiere Node.js (usa node:http y node:zlib).
import http from 'node:http';
import zlib from 'node:zlib';

const PORT = Number(process.env.MOCK_PORT || 5055);
const HOST = '0.0.0.0';

// ---------- Estaciones (campos del backend real) ----------
const ESTACIONES = [
  ['SCC-01', 'Centro', 16.7370, -92.6376, 2120],
  ['SCC-02', 'Periférico Norte', 16.7600, -92.6350, 2090],
  ['SCC-03', 'Periférico Sur', 16.7100, -92.6400, 2230],
  ['SCC-04', 'Barrio de Guadalupe', 16.7380, -92.6150, 2150],
  ['SCC-05', 'Mexicanos', 16.7450, -92.6600, 2105],
  ['SCC-06', 'Tlaxcala', 16.7200, -92.6100, 2180],
  ['SCC-07', 'Terminal', 16.7550, -92.6000, 2200],
  ['SCC-08', 'El Cerrillo', 16.7050, -92.6650, 2300],
].map(([codigo, nombre, lat, lon, elev], i) => ({
  id: `est-${i + 1}`,
  codigo,
  nombre,
  descripcion: 'Estación del mock',
  ubicacion_texto: 'San Cristóbal de las Casas, Chiapas',
  latitud: lat,
  longitud: lon,
  elevacion_msnm: elev,
  activa: true,
  zona_id: 'zona-1',
}));

const UMBRALES = [
  ['PM2.5', 'ug/m3', 12, 35.5, 55.5],
  ['PM10', 'ug/m3', 54, 155, 255],
  ['NO2', 'ug/m3', 40, 100, 200],
  ['SO2', 'ug/m3', 40, 125, 350],
  ['CO', 'ppm', 4.5, 9.5, 15.5],
  ['O3', 'ug/m3', 100, 160, 240],
].map(([c, u, m, a, cr], i) => ({
  id: i + 1,
  contaminante: c,
  unidad: u,
  rango_min_valido: 0,
  rango_max_valido: 2000,
  nivel_moderado: m,
  nivel_alto: a,
  nivel_critico: cr,
  actualizado_en: new Date().toISOString(),
}));

const BASE = { 'PM2.5': 38, PM10: 120, NO2: 70, SO2: 60, CO: 6, O3: 150 };

function valorDe(est, cont, fecha) {
  const i = ESTACIONES.indexOf(est);
  const hora = new Date(fecha).getHours();
  const pico = 1 + 0.35 * Math.exp(-((hora - 8) ** 2) / 8) + 0.3 * Math.exp(-((hora - 19) ** 2) / 8);
  const geo = 0.75 + 0.5 * Math.exp(-(((est.latitud - 16.737) ** 2 + (est.longitud + 92.6376) ** 2)) / 0.0005);
  return +(BASE[cont] * pico * geo * (0.9 + 0.2 * Math.sin(i + hora))).toFixed(2);
}

// ---------- PNG mínimo (RGB) para el DEM Terrarium ----------
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();
function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const t = Buffer.from(type, 'ascii');
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(Buffer.concat([t, data])));
  return Buffer.concat([len, t, data, crc]);
}
function pngRGB(width, height, rgb) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0); ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const raw = Buffer.alloc((width * 3 + 1) * height);
  for (let y = 0; y < height; y++) {
    raw[y * (width * 3 + 1)] = 0;
    for (let x = 0; x < width; x++) {
      const p = y * (width * 3 + 1) + 1 + x * 3;
      raw[p] = rgb(x, y, 0); raw[p + 1] = rgb(x, y, 1); raw[p + 2] = rgb(x, y, 2);
    }
  }
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

const DEM_W = 64, DEM_H = 64;
const DEM_BOUNDS = [-92.68, 16.68, -92.58, 16.78];
function altura(x, y) {
  const fx = x / (DEM_W - 1);
  const fy = y / (DEM_H - 1);
  let z = 2100 + 70 * Math.sin(fx * 6) * Math.cos(fy * 5) + 30 * Math.sin((fx + fy) * 8);
  z += 260 * Math.exp(-(((fx - 0.3) ** 2 + (fy - 0.7) ** 2) / 0.03));
  z += 200 * Math.exp(-(((fx - 0.75) ** 2 + (fy - 0.35) ** 2) / 0.02));
  return Math.round(z);
}
const HEIGHTMAP_PNG = pngRGB(DEM_W, DEM_H, (x, y, ch) => {
  const v = Math.round(altura(x, y)) + 32768;
  const r = Math.floor(v / 256) % 256;
  const g = Math.floor(v) % 256;
  const b = Math.floor((v - Math.floor(v)) * 256);
  return [r, g, b][ch];
});
const TEXTURE_PNG = pngRGB(32, 32, (x, y, ch) => {
  const base = [120 + x * 2, 140 + y * 2, 100];
  return Math.min(255, base[ch]);
});

// ---------- Helpers HTTP ----------
function json(res, code, data) {
  const body = JSON.stringify(data);
  res.writeHead(code, {
    'Content-Type': 'application/json; charset=utf-8',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Accept',
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
  });
  res.end(body);
}

const BBOX = [-92.677, 16.693, -92.588, 16.772];
function interpolar(cont, fecha) {
  const puntos = [];
  const N = 24;
  for (let r = 0; r < N; r++) {
    const lat = BBOX[3] - ((BBOX[3] - BBOX[1]) * r) / (N - 1);
    for (let c = 0; c < N; c++) {
      const lon = BBOX[0] + ((BBOX[2] - BBOX[0]) * c) / (N - 1);
      let num = 0, den = 0;
      for (const e of ESTACIONES) {
        const d2 = (e.latitud - lat) ** 2 + (e.longitud - lon) ** 2;
        if (d2 < 1e-12) { num = valorDe(e, cont, fecha); den = 1; break; }
        const w = 1 / d2;
        num += w * valorDe(e, cont, fecha); den += w;
      }
      puntos.push({ longitud: +lon.toFixed(6), latitud: +lat.toFixed(6), valor: +(num / den).toFixed(2), tipo_dato: 'estimado' });
    }
  }
  const umbral = UMBRALES.find((u) => u.contaminante === cont);
  return {
    contaminante: cont,
    unidad: umbral?.unidad || 'ug/m3',
    fecha_hora: new Date(fecha).toISOString(),
    metodo: 'idw',
    modelo_variograma: 'spherical',
    resolucion_malla: N,
    bbox: BBOX,
    cell_size_deg: (BBOX[2] - BBOX[0]) / (N - 1),
    superficie_interpolada: puntos,
    mediciones_reales: ESTACIONES.map((e) => ({
      tipo_dato: 'medido',
      estacion_id: e.id,
      codigo: e.codigo,
      nombre: e.nombre,
      longitud: e.longitud,
      latitud: e.latitud,
      elevacion_msnm: e.elevacion_msnm,
      valor: valorDe(e, cont, fecha),
      nivel_alerta: 'MODERADO',
      color_hex: '#F0BE1E',
    })),
    umbrales: umbral ? {
      nivel_moderado: umbral.nivel_moderado,
      nivel_alto: umbral.nivel_alto,
      nivel_critico: umbral.nivel_critico,
      unidad: umbral.unidad,
    } : undefined,
  };
}

// ---------- Servidor ----------
const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || `127.0.0.1:${PORT}`}`);
  const path = url.pathname;

  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Accept',
      'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    });
    return res.end();
  }

  // Imágenes del DEM
  if (path === '/api/v1/dem/h/dem.png') {
    res.writeHead(200, { 'Content-Type': 'image/png', 'Access-Control-Allow-Origin': '*' });
    return res.end(HEIGHTMAP_PNG);
  }
  if (path === '/api/v1/dem/t/texture.png') {
    res.writeHead(200, { 'Content-Type': 'image/png', 'Access-Control-Allow-Origin': '*' });
    return res.end(TEXTURE_PNG);
  }

  if (path === '/api/v1/auth/login' && req.method === 'POST') {
    let body = '';
    for await (const c of req) body += c;
    let data = {};
    try { data = JSON.parse(body); } catch { /* vacío */ }
    if (!data.email || !data.password) return json(res, 422, { detail: 'Credenciales incompletas' });
    return json(res, 200, {
      access_token: 'mock.jwt.token',
      token_type: 'bearer',
      usuario: { id: 'u-1', email: data.email, nombre_completo: 'Administrador Mock', rol: 'administrador' },
    });
  }
  if (path === '/api/v1/auth/logout') return json(res, 200, { message: 'Sesión cerrada' });

  const auth = req.headers.authorization || '';
  if (!auth.startsWith('Bearer ')) return json(res, 401, { detail: 'No autenticado' });

  const q = Object.fromEntries(url.searchParams.entries());

  if (path === '/api/v1/auth/me') {
    return json(res, 200, { id: 'u-1', email: 'admin@atmosmap.org', nombre_completo: 'Administrador Mock', rol: 'administrador' });
  }
  if (path === '/api/v1/estaciones') return json(res, 200, ESTACIONES);
  if (path === '/api/v1/puntos-geograficos') {
    return json(res, 200, [
      { id: 'p1', nombre: 'Mirador Norte', descripcion: 'Punto de referencia', latitud: 16.755, longitud: -92.635, elevacion_msnm: 2210 },
      { id: 'p2', nombre: 'Parque Central', descripcion: 'Punto de referencia', latitud: 16.737, longitud: -92.638, elevacion_msnm: 2120 },
      { id: 'p3', nombre: 'Reserva El Zapotal', descripcion: 'Punto de referencia', latitud: 16.725, longitud: -92.605, elevacion_msnm: 2300 },
    ]);
  }
  if (path === '/api/v1/zonas') {
    return json(res, 200, [{
      id: 'zona-1', nombre: 'Valle Central', descripcion: 'Zona de estudio', area_km2: 42.6,
      poligono_geojson: { type: 'Polygon', coordinates: [[[-92.675, 16.70], [-92.605, 16.70], [-92.595, 16.755], [-92.62, 16.77], [-92.675, 16.745], [-92.675, 16.70]]] },
    }]);
  }
  if (path === '/api/v1/umbrales') return json(res, 200, UMBRALES);
  if (path === '/api/v1/dem') {
    return json(res, 200, [{
      id: 'dem-1', nombre: 'DEM San Cristóbal', formato: 'png',
      resolucion_metros: 30, elevacion_min_msnm: 2000, elevacion_max_msnm: 2600,
      bounds: DEM_BOUNDS,
      heightmap_url: '/api/v1/dem/h/dem.png',
      texture_url: '/api/v1/dem/t/texture.png',
      elevation_decoder: { rScaler: 256, gScaler: 1, bScaler: 0.00390625, offset: -32768 },
    }]);
  }
  if (path === '/api/v1/mediciones/contaminantes') {
    const cont = q.contaminante || 'PM2.5';
    const fecha = q.fecha_inicio ? new Date(new Date(q.fecha_inicio).getTime() + 30 * 60000) : new Date();
    return json(res, 200, ESTACIONES.map((e) => ({
      id: `m-${e.id}`, estacion_id: e.id, contaminante: cont,
      valor: valorDe(e, cont, fecha), unidad: 'ug/m3',
      fecha_hora: fecha.toISOString(), tipo_dato: 'medido',
    })));
  }
  if (path === '/api/v1/mapas/interpolar' && req.method === 'POST') {
    let body = '';
    for await (const c of req) body += c;
    let data = {};
    try { data = JSON.parse(body); } catch { /* vacío */ }
    return json(res, 200, interpolar(data.contaminante || 'PM2.5', data.fecha_hora || new Date().toISOString()));
  }
  if (path === '/api/v1/analitica/zonas-criticas') {
    const cont = q.contaminante || 'PM2.5';
    const fecha = q.fecha_inicio ? new Date(new Date(q.fecha_inicio).getTime() + 60 * 60000) : new Date();
    const umbral = UMBRALES.find((u) => u.contaminante === cont);
    const ranking = ESTACIONES.map((e) => {
      const v = valorDe(e, cont, fecha);
      return {
        estacion_id: e.id, codigo: e.codigo, nombre: e.nombre,
        promedio: v, maximo: +(v * 1.1).toFixed(2),
        nivel_alerta: v >= umbral.nivel_critico ? 'CRITICO' : v >= umbral.nivel_alto ? 'ALTO' : 'MODERADO',
      };
    }).sort((a, b) => b.promedio - a.promedio);
    const vals = ranking.map((r) => r.promedio);
    return json(res, 200, {
      contaminante: cont, unidad: umbral.unidad, umbral: umbral.nivel_critico, fecha,
      estadisticas: {
        minimo: Math.min(...vals), maximo: Math.max(...vals),
        promedio: +(vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2),
        desviacion_estandar: 12.5, total_mediciones: ESTACIONES.length,
      },
      ranking_estaciones: ranking,
      puntos_criticos: ranking.filter((r) => r.promedio >= umbral.nivel_alto).map((r) => {
        const e = ESTACIONES.find((x) => x.id === r.estacion_id);
        return { tipo_dato: 'estimado', longitud: e.longitud, latitud: e.latitud, valor: r.promedio, nivel_alerta: r.nivel_alerta, referencia: e.codigo };
      }),
    });
  }
  const mHist = path.match(/^\/api\/v1\/estaciones\/([^/]+)\/historial$/);
  if (mHist) {
    const est = ESTACIONES.find((e) => e.id === mHist[1] || e.codigo === mHist[1]) || ESTACIONES[0];
    const ahora = Date.now();
    const filas = [];
    for (let h = 23; h >= 0; h--) {
      const t = new Date(ahora - h * 3600000);
      for (const cont of ['PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3']) {
        filas.push({ fecha_hora: t.toISOString(), contaminante: cont, valor: valorDe(est, cont, t), unidad: cont === 'CO' ? 'ppm' : 'ug/m3' });
      }
    }
    return json(res, 200, { estacion: { id: est.id, codigo: est.codigo }, ultimas_contaminantes: filas });
  }

  return json(res, 404, { detail: `No encontrado: ${req.method} ${path}` });
});

server.listen(PORT, HOST, () => {
  console.log(`Mock AtmosMap API escuchando en http://127.0.0.1:${PORT}/api/v1`);
});
