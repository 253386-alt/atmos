// Datos de demostración de San Cristóbal de las Casas.
// Se usan solo cuando no hay API configurada o cuando el usuario elige "Usar demo".
import { UMBRALES, UNIDADES, normalizarContaminante, estadisticas } from './colors.js';

export const CONTAMINANTES = ['PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3'];

export const DEMO_ESTACIONES = [
  ['SCC-01', 'Centro', 16.7370, -92.6376, 2120],
  ['SCC-02', 'Periférico Norte', 16.7600, -92.6350, 2090],
  ['SCC-03', 'Periférico Sur', 16.7100, -92.6400, 2230],
  ['SCC-04', 'Barrio de Guadalupe', 16.7380, -92.6150, 2150],
  ['SCC-05', 'Mexicanos', 16.7450, -92.6600, 2105],
  ['SCC-06', 'Tlaxcala', 16.7200, -92.6100, 2180],
  ['SCC-07', 'Terminal', 16.7550, -92.6000, 2200],
  ['SCC-08', 'El Cerrillo', 16.7050, -92.6650, 2300],
].map(([codigo, nombre, lat, lon, elevacion], i) => ({
  id: `demo-${i + 1}`,
  codigo,
  nombre,
  descripcion: 'Estación de demostración',
  ubicacion_texto: 'San Cristóbal de las Casas, Chiapas',
  ubicacion: 'San Cristóbal de las Casas, Chiapas',
  lat,
  lon,
  elevacion,
  activa: true,
}));

export const DEMO_PUNTOS = [
  { id: 'punto-1', nombre: 'Mirador Norte', descripcion: 'Punto de referencia', lat: 16.7550, lon: -92.6350, elevacion: 2210 },
  { id: 'punto-2', nombre: 'Parque Central', descripcion: 'Punto de referencia', lat: 16.7370, lon: -92.6380, elevacion: 2120 },
  { id: 'punto-3', nombre: 'Zona Industrial', descripcion: 'Punto de referencia', lat: 16.7150, lon: -92.6550, elevacion: 2240 },
  { id: 'punto-4', nombre: 'Reserva El Zapotal', descripcion: 'Punto de referencia', lat: 16.7250, lon: -92.6050, elevacion: 2300 },
];

export const DEMO_ZONAS = [
  {
    id: 'zona-demo',
    nombre: 'Valle Central (demo)',
    descripcion: 'Zona de estudio de demostración',
    area_km2: 42.6,
    poligono_geojson: {
      type: 'Polygon',
      coordinates: [[
        [-92.6750, 16.7000],
        [-92.6050, 16.7000],
        [-92.5950, 16.7550],
        [-92.6200, 16.7700],
        [-92.6750, 16.7450],
        [-92.6750, 16.7000],
      ]],
    },
  },
];

export const DEMO_UMBRALES = Object.entries(UMBRALES).map(([cont, u]) => ({
  contaminante: cont,
  unidad: UNIDADES[cont],
  rango_min_valido: 0,
  rango_max_valido: 2000,
  nivel_moderado: u[0],
  nivel_alto: u[1],
  nivel_critico: u[2],
}));

const BASE_CONT = { 'PM2.5': 28, PM10: 70, NO2: 45, SO2: 20, CO: 3.5, O3: 50 };

function hashTexto(s) {
  let h = 2166136261;
  for (let i = 0; i < String(s).length; i++) {
    h ^= String(s).charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

const semilla = (s) => {
  const x = Math.sin(s * 9301 + 49297) * 233280;
  return x - Math.floor(x);
};

function aMs(t) {
  if (t instanceof Date) return t.getTime();
  if (typeof t === 'number') return t;
  const ms = new Date(t).getTime();
  return Number.isFinite(ms) ? ms : Date.now();
}

// Valor simulado determinista: depende de estación, contaminante y hora.
export function valorDemo(est, cont, t) {
  const ms = aMs(t);
  const c = normalizarContaminante(cont);
  const hora = new Date(ms).getHours();
  const pico = 1 + 0.5 * Math.exp(-((hora - 8) ** 2) / 8) + 0.4 * Math.exp(-((hora - 19) ** 2) / 8);
  const centro = 1 + 1.4 * Math.exp(-(((est.lat - 16.737) ** 2 + (est.lon + 92.6376) ** 2)) / 0.0004);
  const ruido = 0.8 + 0.4 * semilla(hashTexto(est.codigo || est.id) + c.length * 3 + Math.floor(ms / 3.6e6));
  const base = BASE_CONT[c] ?? 30;
  return +(base * pico * centro * ruido).toFixed(2);
}

export function medicionesDemo(cont, fecha, estaciones) {
  return (estaciones || []).map((e) => ({
    estacion_id: e.id,
    contaminante: normalizarContaminante(cont),
    valor: valorDemo(e, cont, fecha),
    unidad: UNIDADES[normalizarContaminante(cont)],
    fecha,
    tipo_dato: 'medido',
  }));
}

export function zonasCriticasDemo(cont, estaciones, valores) {
  const c = normalizarContaminante(cont);
  const umbral = (UMBRALES[c] || UMBRALES['PM2.5'])[2];
  const filas = (estaciones || [])
    .map((e) => ({ estacion: e, valor: Number(valores?.[e.id]) }))
    .filter((f) => Number.isFinite(f.valor));
  const ranking = [...filas]
    .sort((a, b) => b.valor - a.valor)
    .map((f) => ({
      estacion_id: f.estacion.id,
      codigo: f.estacion.codigo,
      nombre: f.estacion.nombre,
      promedio: f.valor,
      maximo: f.valor,
      nivel_alerta: f.valor >= umbral ? 'CRITICO' : f.valor >= (UMBRALES[c] || [0, 0, 1])[1] ? 'ALTO' : 'MODERADO',
    }));
  return {
    contaminante: c,
    unidad: UNIDADES[c],
    umbral,
    estadisticas: estadisticas(valores),
    ranking_estaciones: ranking,
    puntos_criticos: filas
      .filter((f) => f.valor >= umbral)
      .map((f) => ({
        tipo_dato: 'medido',
        longitud: f.estacion.lon,
        latitud: f.estacion.lat,
        valor: f.valor,
        nivel_alerta: 'CRITICO',
        referencia: f.estacion.codigo,
      })),
  };
}

export function historialDemo(est, ahora = Date.now()) {
  const out = [];
  for (let h = 23; h >= 0; h--) {
    const t = ahora - h * 3.6e6;
    for (const c of CONTAMINANTES) {
      out.push({
        fecha: new Date(t).toISOString(),
        contaminante: c,
        valor: valorDemo(est, c, t),
        unidad: UNIDADES[c],
      });
    }
  }
  return out;
}

export function bboxDe(estaciones, margen = 0.012) {
  const lats = estaciones.map((e) => Number(e.lat)).filter(Number.isFinite);
  const lons = estaciones.map((e) => Number(e.lon)).filter(Number.isFinite);
  if (!lats.length || !lons.length) return [-92.70, 16.68, -92.58, 16.78];
  return [
    Math.min(...lons) - margen,
    Math.min(...lats) - margen,
    Math.max(...lons) + margen,
    Math.max(...lats) + margen,
  ];
}

export function expandirBBox(bbox, factor = 0.06) {
  const [w, s, e, n] = bbox;
  const dx = (e - w) * factor;
  const dy = (n - s) * factor;
  return [w - dx, s - dy, e + dx, n + dy];
}
