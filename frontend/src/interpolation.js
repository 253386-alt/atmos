// Interpolación IDW de respaldo y utilidades de canvas (RF-06.7 / RF-06.8).
// El cálculo oficial IDW/Kriging es del backend de Nafate; esto solo se usa
// cuando no hay API o cuando el backend no puede interpolar.
import { colorDe, cssColor, normalizarContaminante } from './colors.js';

export function idwGrid(puntos, bbox, rows = 96, cols = 96, p = 2) {
  const validos = (puntos || [])
    .map((q) => ({ lat: Number(q.lat), lon: Number(q.lon), valor: Number(q.valor) }))
    .filter((q) => Number.isFinite(q.lat) && Number.isFinite(q.lon) && Number.isFinite(q.valor));
  if (!validos.length) return null;

  let [w, s, e, n] = (bbox || []).map(Number);
  if (![w, s, e, n].every(Number.isFinite) || e <= w || n <= s) {
    w = Math.min(...validos.map((q) => q.lon)) - 0.01;
    e = Math.max(...validos.map((q) => q.lon)) + 0.01;
    s = Math.min(...validos.map((q) => q.lat)) - 0.01;
    n = Math.max(...validos.map((q) => q.lat)) + 0.01;
  }
  rows = Math.max(2, Math.floor(rows));
  cols = Math.max(2, Math.floor(cols));

  const values = new Float32Array(rows * cols);
  for (let r = 0; r < rows; r++) {
    const lat = n - ((n - s) * r) / (rows - 1);
    for (let c = 0; c < cols; c++) {
      const lon = w + ((e - w) * c) / (cols - 1);
      let num = 0;
      let den = 0;
      for (const q of validos) {
        const d2 = (q.lat - lat) ** 2 + (q.lon - lon) ** 2;
        if (d2 < 1e-14) {
          num = q.valor;
          den = 1;
          break;
        }
        const wgt = 1 / Math.pow(d2, p / 2);
        num += wgt * q.valor;
        den += wgt;
      }
      values[r * cols + c] = den ? num / den : NaN;
    }
  }
  return { rows, cols, bbox: [w, s, e, n], values };
}

export function gridACanvas(grid, cont, alpha = 0.62) {
  if (!grid) return null;
  const { rows, cols, values } = grid;
  const cv = document.createElement('canvas');
  cv.width = cols;
  cv.height = rows;
  const ctx = cv.getContext('2d');
  const img = ctx.createImageData(cols, rows);
  const c = normalizarContaminante(cont);
  const a = Math.round(Math.min(1, Math.max(0, alpha)) * 255);
  for (let i = 0; i < values.length; i++) {
    const v = Number(values[i]);
    const p = i * 4;
    if (!Number.isFinite(v)) {
      img.data[p + 3] = 0;
      continue;
    }
    const [r, g, b] = colorDe(c, v);
    img.data[p] = r;
    img.data[p + 1] = g;
    img.data[p + 2] = b;
    img.data[p + 3] = a;
  }
  ctx.putImageData(img, 0, 0);
  return cv;
}

// Mapa de calor: solo realza lo que supera el umbral crítico (RF-07.4).
export function calorACanvas(grid, umbral) {
  if (!grid) return null;
  const { rows, cols, values } = grid;
  let max = -Infinity;
  for (let i = 0; i < values.length; i++) {
    const v = Number(values[i]);
    if (Number.isFinite(v) && v > max) max = v;
  }
  if (!Number.isFinite(max) || max <= umbral) return null;
  const rango = Math.max(1e-6, max - umbral);

  const cv = document.createElement('canvas');
  cv.width = cols;
  cv.height = rows;
  const ctx = cv.getContext('2d');
  const img = ctx.createImageData(cols, rows);
  for (let i = 0; i < values.length; i++) {
    const v = Number(values[i]);
    const p = i * 4;
    if (!Number.isFinite(v) || v <= umbral) {
      img.data[p + 3] = 0;
      continue;
    }
    const t = Math.min(1, (v - umbral) / rango);
    img.data[p] = 255;
    img.data[p + 1] = Math.round(225 * (1 - t));
    img.data[p + 2] = Math.round(35 * (1 - t));
    img.data[p + 3] = Math.round((0.18 + 0.77 * t) * 255);
  }
  ctx.putImageData(img, 0, 0);
  return cv;
}

export function componerTextura(base, overlay, alpha = 0.68) {
  if (!base) return overlay || null;
  if (!overlay) return base;
  const cv = document.createElement('canvas');
  cv.width = base.width;
  cv.height = base.height;
  const ctx = cv.getContext('2d');
  ctx.drawImage(base, 0, 0, cv.width, cv.height);
  ctx.globalAlpha = Math.min(1, Math.max(0, alpha));
  ctx.drawImage(overlay, 0, 0, cv.width, cv.height);
  ctx.globalAlpha = 1;
  return cv;
}

export function gridEstadisticas(grid) {
  if (!grid) return null;
  let n = 0;
  let min = Infinity;
  let max = -Infinity;
  let suma = 0;
  for (let i = 0; i < grid.values.length; i++) {
    const v = Number(grid.values[i]);
    if (!Number.isFinite(v)) continue;
    n++;
    suma += v;
    if (v < min) min = v;
    if (v > max) max = v;
  }
  if (!n) return null;
  return { n, min, max, prom: suma / n };
}

export { cssColor };
