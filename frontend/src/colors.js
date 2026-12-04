// Escalas de color por nivel de contaminación (RF-06.3, RF-06.4).
// Los valores por defecto coinciden con `database/seed.sql` del backend AtmosMap;
// si la API está disponible se reemplazan con GET /api/v1/umbrales (RF-07.2).

export const UNIDADES = {
  'PM2.5': 'µg/m³',
  PM10: 'µg/m³',
  NO2: 'µg/m³',
  SO2: 'µg/m³',
  CO: 'ppm',
  O3: 'µg/m³',
};

// Unidad literal que espera el backend (solo acepta "ug/m3" o "ppm").
export function unidadBackend(cont) {
  return normalizarContaminante(cont) === 'CO' ? 'ppm' : 'ug/m3';
}

// 3 umbrales => 4 niveles: Bueno | Moderado | Alto | Crítico
export const UMBRALES = {
  'PM2.5': [12, 35.5, 55.5],
  PM10: [54, 155, 255],
  NO2: [40, 100, 200],
  SO2: [40, 125, 350],
  CO: [4.5, 9.5, 15.5],
  O3: [100, 160, 240],
};

export const NIVELES = [
  { nombre: 'Bueno', color: [46, 160, 67] },
  { nombre: 'Moderado', color: [240, 190, 30] },
  { nombre: 'Alto', color: [235, 120, 30] },
  { nombre: 'Crítico', color: [200, 45, 45] },
];

export const COLOR_SIN_DATO = [150, 156, 160];

export function normalizarContaminante(cont) {
  const s = String(cont || '').trim().toUpperCase();
  if (s === 'PM2.5' || s === 'PM25') return 'PM2.5';
  if (s === 'NO₂' || s === 'NO2') return 'NO2';
  if (s === 'SO₂' || s === 'SO2') return 'SO2';
  if (s === 'O₃' || s === 'O3') return 'O3';
  return s;
}

export function unidadBonita(u) {
  const s = String(u || '').trim();
  if (!s) return '';
  if (/^(ug\/m3|µg\/m3|μg\/m3|ug\/m³|µg\/m³)$/i.test(s)) return 'µg/m³';
  return s;
}

export function setUmbralesDesdeApi(lista) {
  if (!Array.isArray(lista)) return;
  for (const item of lista) {
    const cont = normalizarContaminante(item?.contaminante);
    if (!cont || !UMBRALES[cont]) continue;
    const vals = [item.nivel_moderado, item.nivel_alto, item.nivel_critico].map(Number);
    if (vals.every(Number.isFinite) && vals[0] < vals[1] && vals[1] < vals[2]) {
      UMBRALES[cont] = vals;
    }
    if (item.unidad) UNIDADES[cont] = unidadBonita(item.unidad);
  }
}

export function nivelDe(cont, valor) {
  if (!Number.isFinite(Number(valor))) return -1;
  const u = UMBRALES[normalizarContaminante(cont)] || UMBRALES['PM2.5'];
  let i = 0;
  while (i < u.length && Number(valor) > u[i]) i++;
  return i;
}

export function nivelInfo(cont, valor) {
  const i = nivelDe(cont, valor);
  if (i < 0) return { indice: -1, nombre: 'Sin dato', color: COLOR_SIN_DATO };
  return { indice: i, nombre: NIVELES[i].nombre, color: NIVELES[i].color };
}

export function colorDe(cont, valor) {
  return nivelInfo(cont, valor).color;
}

export function cssColor(c, a = 1) {
  const [r, g, b] = Array.isArray(c) ? c : [150, 150, 150];
  return `rgba(${r},${g},${b},${a})`;
}

export function fmtNumero(v, decimales = 1) {
  if (!Number.isFinite(Number(v))) return '—';
  return Number(v).toLocaleString('es-MX', {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimales,
  });
}

export function dibujarLeyenda(el, cont, opciones = {}) {
  if (!el) return;
  const c = normalizarContaminante(cont);
  const u = UMBRALES[c] || UMBRALES['PM2.5'];
  const unidad = unidadBonita(opciones.unidad || UNIDADES[c] || '');
  const rangos = NIVELES.map((n, i) => {
    const desde = i === 0 ? 0 : u[i - 1];
    const hasta = i < u.length ? u[i] : null;
    const txt = hasta === null
      ? `> ${fmtNumero(u[u.length - 1])}`
      : `${fmtNumero(desde)} – ${fmtNumero(hasta)}`;
    return `<div class="leyenda-item"><i style="background:${cssColor(n.color)}"></i><span>${n.nombre}</span><b>${txt}</b></div>`;
  }).join('');
  el.innerHTML = `
    <div class="leyenda-titulo">${c}${unidad ? ` <small>(${unidad})</small>` : ''}</div>
    ${rangos}
    <div class="leyenda-item sin-dato"><i style="background:${cssColor(COLOR_SIN_DATO)}"></i><span>Sin dato</span><b>—</b></div>
    <p class="leyenda-nota">Círculos = mediciones reales · Superficie = valores estimados por interpolación</p>`;
}

export function estadisticas(valores) {
  const nums = Object.values(valores || {}).map(Number).filter(Number.isFinite);
  if (!nums.length) return null;
  const suma = nums.reduce((a, b) => a + b, 0);
  const prom = suma / nums.length;
  const varianza = nums.reduce((a, b) => a + (b - prom) ** 2, 0) / nums.length;
  return {
    n: nums.length,
    min: Math.min(...nums),
    max: Math.max(...nums),
    prom,
    desv: Math.sqrt(varianza),
  };
}
