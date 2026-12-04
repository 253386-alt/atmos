// Importación y procesamiento de DEM (RF-02.1, RF-02.2).
// Formatos: ESRI ASCII Grid (.asc), matriz CSV/TXT y GeoTIFF (.tif/.tiff).
import { expandirBBox } from './demo.js';

const ES_NODATA = (v) => !Number.isFinite(v) || v <= -9999;

function leerCabecera(lineas) {
  const h = {};
  let i = 0;
  while (i < lineas.length && i < 24) {
    const linea = lineas[i].trim();
    if (!linea) { i++; continue; }
    const m = linea.match(/^([A-Za-z_]+)\s+(-?[\d.eE+]+)/);
    if (!m) break;
    h[m[1].toLowerCase()] = Number(m[2]);
    i++;
  }
  return { h, inicio: i };
}

export function parseDEM(texto, bboxPorDefecto) {
  const lineas = String(texto || '').trim().split(/\r?\n/);
  if (!lineas.length || !lineas[0]) throw new Error('El archivo DEM está vacío.');

  const { h, inicio } = leerCabecera(lineas);
  const csx = h.cellsize ?? h.dx;
  const csy = h.cellsize ?? h.dy;
  let bbox = bboxPorDefecto;

  if (Number.isFinite(h.xllcorner) || Number.isFinite(h.xllcenter)) {
    const x0 = (h.xllcorner ?? h.xllcenter) - (h.xllcenter != null ? (csx || 0) / 2 : 0);
    const y0 = (h.yllcorner ?? h.yllcenter) - (h.yllcenter != null ? (csy || 0) / 2 : 0);
    // Solo se usa como georreferencia si parece estar en grados.
    if (Number.isFinite(x0) && Number.isFinite(y0) && Math.abs(x0) <= 180 && Math.abs(y0) <= 90 && csx > 0 && csy > 0) {
      bbox = [x0, y0, x0 + csx * h.ncols, y0 + csy * h.nrows];
    }
  }

  const filas = lineas.slice(inicio)
    .map((l) => l.trim().split(/[\s,;]+/).map(Number))
    .filter((f) => f.length > 0 && f.every((x) => Number.isFinite(x)));

  if (filas.length < 2 || filas[0].length < 2) {
    throw new Error('El archivo DEM no contiene una matriz válida (se necesitan al menos 2×2 celdas).');
  }
  const cols = filas[0].length;
  const rows = filas.length;
  if (filas.some((f) => f.length !== cols)) {
    throw new Error('Las filas del DEM tienen distinta longitud.');
  }

  const nodata = Number.isFinite(h.nodata_value) ? h.nodata_value : undefined;
  return construir(rows, cols, filas.flat(), bbox, nodata);
}

// Lee un archivo del selector: .asc/.txt/.csv/.tif/.tiff
export async function parseDEMArchivo(file, bboxPorDefecto) {
  const nombre = String(file?.name || '').toLowerCase();
  if (nombre.endsWith('.tif') || nombre.endsWith('.tiff')) {
    return parseGeoTIFF(await file.arrayBuffer(), bboxPorDefecto);
  }
  return parseDEM(await file.text(), bboxPorDefecto);
}

export async function parseGeoTIFF(buffer, bboxPorDefecto) {
  let fromArrayBuffer;
  try {
    ({ fromArrayBuffer } = await import('geotiff'));
  } catch {
    throw new Error('No se pudo cargar el lector GeoTIFF. Usa .asc o CSV.');
  }
  const tiff = await fromArrayBuffer(buffer);
  const image = await tiff.getImage();
  const cols = image.getWidth();
  const rows = image.getHeight();
  if (cols < 2 || rows < 2) throw new Error('El GeoTIFF no contiene una matriz válida.');

  const rasters = await image.readRasters({ samples: [0], interleave: true });
  const data = Array.from(rasters, Number);

  let bbox = bboxPorDefecto;
  let aviso = '';
  try {
    const [minX, minY, maxX, maxY] = image.getBoundingBox();
    if ([minX, minY, maxX, maxY].every(Number.isFinite) && Math.abs(minX) <= 180 && Math.abs(maxX) <= 180 && Math.abs(minY) <= 90 && Math.abs(maxY) <= 90 && maxX > minX && maxY > minY) {
      bbox = [minX, minY, maxX, maxY];
    } else {
      aviso = 'GeoTIFF en coordenadas proyectadas: se ajustó al área de las estaciones.';
    }
  } catch {
    aviso = 'El GeoTIFF no tiene georreferencia legible; se ajustó al área de las estaciones.';
  }

  let nodata;
  try {
    const nd = Number(image.getGDALNoData?.());
    if (Number.isFinite(nd)) nodata = nd;
  } catch { /* sin NODATA */ }

  const dem = construir(rows, cols, data, bbox, nodata);
  if (aviso) dem.aviso = aviso;
  return dem;
}

// Convierte una imagen Terrarium RGB del backend a una matriz de elevaciones.
export function demDesdeTerrarium(canvas, bbox, decoder = {}) {
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const { width: cols, height: rows } = canvas;
  const img = ctx.getImageData(0, 0, cols, rows).data;
  const rs = Number(decoder.rScaler ?? 256);
  const gs = Number(decoder.gScaler ?? 1);
  const bs = Number(decoder.bScaler ?? 1 / 256);
  const off = Number(decoder.offset ?? -32768);
  const data = new Float32Array(rows * cols);
  for (let i = 0, p = 0; i < data.length; i++, p += 4) {
    data[i] = img[p] * rs + img[p + 1] * gs + img[p + 2] * bs + off;
  }
  return construirDesdeValores(rows, cols, data, bbox);
}

function construirDesdeValores(rows, cols, arr, bbox) {
  const data = Float32Array.from(arr);
  let min = Infinity;
  let max = -Infinity;
  for (let i = 0; i < data.length; i++) {
    const v = data[i];
    if (Number.isFinite(v)) {
      if (v < min) min = v;
      if (v > max) max = v;
    }
  }
  if (!Number.isFinite(min)) throw new Error('El DEM no contiene elevaciones válidas.');
  return { rows, cols, data, min, max, bbox };
}

function construir(rows, cols, arr, bbox, nodata) {
  const data = new Float32Array(rows * cols);
  const huecos = [];
  let min = Infinity;
  let max = -Infinity;

  for (let i = 0; i < rows * cols; i++) {
    const v = Number(arr[i]);
    const esNodata = nodata != null ? Math.abs(v - nodata) < 1e-6 : ES_NODATA(v);
    if (!Number.isFinite(v) || esNodata) {
      data[i] = NaN;
      huecos.push(i);
    } else {
      data[i] = v;
      if (v < min) min = v;
      if (v > max) max = v;
    }
  }
  if (!Number.isFinite(min)) throw new Error('El DEM no contiene elevaciones válidas.');

  rellenarHuecos(data, rows, cols, huecos);
  // Recalcular extremos después del relleno.
  min = Infinity; max = -Infinity;
  for (let i = 0; i < data.length; i++) {
    if (data[i] < min) min = data[i];
    if (data[i] > max) max = data[i];
  }
  return { rows, cols, data, min, max, bbox };
}

function rellenarHuecos(data, rows, cols, huecos) {
  const pendientes = new Set(huecos);
  for (let pasada = 0; pasada < 8 && pendientes.size; pasada++) {
    const cambios = [];
    for (const i of pendientes) {
      const r = Math.floor(i / cols);
      const c = i % cols;
      let suma = 0;
      let n = 0;
      if (r > 0 && Number.isFinite(data[i - cols])) { suma += data[i - cols]; n++; }
      if (r < rows - 1 && Number.isFinite(data[i + cols])) { suma += data[i + cols]; n++; }
      if (c > 0 && Number.isFinite(data[i - 1])) { suma += data[i - 1]; n++; }
      if (c < cols - 1 && Number.isFinite(data[i + 1])) { suma += data[i + 1]; n++; }
      if (n) cambios.push([i, suma / n]);
    }
    for (const [i, v] of cambios) {
      data[i] = v;
      pendientes.delete(i);
    }
  }
  if (!pendientes.size) return;
  let min = Infinity;
  for (let i = 0; i < data.length; i++) if (Number.isFinite(data[i]) && data[i] < min) min = data[i];
  for (const i of pendientes) data[i] = min;
}

// DEM de ejemplo: cubre holgadamente el área de las estaciones.
export function demoDEM(bbox, { rows = 128, cols = 128 } = {}) {
  const [w, s, e, n] = expandirBBox(bbox, 0.08);
  const picos = [
    [0.18, 0.22, 0.14, 420],
    [0.78, 0.30, 0.17, 340],
    [0.52, 0.88, 0.20, 460],
    [0.08, 0.82, 0.11, 280],
    [0.62, 0.55, 0.10, 180],
  ];
  const arr = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = c / (cols - 1);
      const y = r / (rows - 1);
      let z = 2090 + 55 * Math.sin(x * 6.5) * Math.cos(y * 5.2) + 25 * Math.sin((x + y) * 9);
      for (const [px, py, sigma, h] of picos) {
        z += h * Math.exp(-(((x - px) ** 2 + (y - py) ** 2) / (2 * sigma * sigma)));
      }
      arr.push(z);
    }
  }
  const dem = construirDesdeValores(rows, cols, arr, [w, s, e, n]);
  dem.nombre = 'Terreno de demostración';
  return dem;
}

// Altura interpolada bilinealmente en (lat, lon).
export function elevacionEn(dem, lat, lon) {
  if (!dem) return 0;
  const [w, s, e, n] = dem.bbox;
  const u = Math.min(1, Math.max(0, (Number(lon) - w) / (e - w)));
  const v = Math.min(1, Math.max(0, (n - Number(lat)) / (n - s)));
  const x = u * (dem.cols - 1);
  const y = v * (dem.rows - 1);
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const x1 = Math.min(dem.cols - 1, x0 + 1);
  const y1 = Math.min(dem.rows - 1, y0 + 1);
  const fx = x - x0;
  const fy = y - y0;
  const z00 = dem.data[y0 * dem.cols + x0];
  const z10 = dem.data[y0 * dem.cols + x1];
  const z01 = dem.data[y1 * dem.cols + x0];
  const z11 = dem.data[y1 * dem.cols + x1];
  const z = z00 * (1 - fx) * (1 - fy) + z10 * fx * (1 - fy) + z01 * (1 - fx) * fy + z11 * fx * fy;
  return Number.isFinite(z) ? z : dem.min;
}

export function estacionesFueraDelDEM(dem, estaciones) {
  const [w, s, e, n] = dem.bbox;
  return (estaciones || []).filter(
    (p) => Number(p.lon) < w || Number(p.lon) > e || Number(p.lat) < s || Number(p.lat) > n,
  );
}

// Textura hipsométrica + sombreado (hillshade) a partir del DEM.
export function crearTexturaTerreno(dem) {
  const { rows, cols, data, min, max, bbox } = dem;
  const [w, s, e, n] = bbox;
  const canvas = document.createElement('canvas');
  canvas.width = cols;
  canvas.height = rows;
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(cols, rows);

  const latMedia = ((s + n) / 2) * (Math.PI / 180);
  const dx = Math.max(1, ((e - w) * 111320 * Math.cos(latMedia)) / Math.max(1, cols - 1));
  const dy = Math.max(1, ((n - s) * 110540) / Math.max(1, rows - 1));
  const rango = Math.max(1e-6, max - min);

  // Luz desde el noroeste, 45° de altitud.
  const az = (315 * Math.PI) / 180;
  const alt = (45 * Math.PI) / 180;
  const lx = Math.sin(az) * Math.cos(alt);
  const ly = Math.cos(az) * Math.cos(alt);
  const lz = Math.sin(alt);

  const rampa = [
    [0.00, [45, 92, 72]],
    [0.35, [103, 133, 86]],
    [0.60, [186, 168, 118]],
    [0.80, [156, 122, 92]],
    [1.00, [235, 234, 226]],
  ];
  const colorRampa = (t) => {
    for (let i = 1; i < rampa.length; i++) {
      if (t <= rampa[i][0]) {
        const [a, ca] = rampa[i - 1];
        const [b, cb] = rampa[i];
        const f = (t - a) / Math.max(1e-6, b - a);
        return [
          ca[0] + (cb[0] - ca[0]) * f,
          ca[1] + (cb[1] - ca[1]) * f,
          ca[2] + (cb[2] - ca[2]) * f,
        ];
      }
    }
    return rampa[rampa.length - 1][1];
  };

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const i = r * cols + c;
      const z = data[i];
      const zl = data[r * cols + Math.max(0, c - 1)];
      const zr = data[r * cols + Math.min(cols - 1, c + 1)];
      const zu = data[Math.max(0, r - 1) * cols + c];
      const zd = data[Math.min(rows - 1, r + 1) * cols + c];
      const dzdx = (zr - zl) / (2 * dx);
      const dzdy = (zd - zu) / (2 * dy);
      const nx = -dzdx;
      const ny = -dzdy;
      const nz = 1;
      const norma = Math.hypot(nx, ny, nz);
      const sombra = Math.max(0, (nx * lx + ny * ly + nz * lz) / norma);
      const factor = 0.58 + 0.55 * sombra;
      const t = Math.min(1, Math.max(0, (z - min) / rango));
      const [cr, cg, cb] = colorRampa(t);
      const p = i * 4;
      img.data[p] = Math.min(255, Math.round(cr * factor));
      img.data[p + 1] = Math.min(255, Math.round(cg * factor));
      img.data[p + 2] = Math.min(255, Math.round(cb * factor));
      img.data[p + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return canvas;
}
