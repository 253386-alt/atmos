"""Servicio de procesamiento de Modelos Digitales de Elevación (DEM) con Rasterio y Terrarium RGB."""

from pathlib import Path
import shutil
from typing import Tuple
import uuid

from fastapi import HTTPException, status
import numpy as np
from PIL import Image
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject

from app.core.config import settings

UPLOAD_DIR = Path(settings.UPLOAD_DIR) / "dem"
TERRARIUM_OFFSET = 32768.0


def elevacion_a_terrarium(z: np.ndarray) -> np.ndarray:
    """Codifica elevación en metros a RGB Mapzen Terrarium."""
    v = np.clip(z.astype(np.float64) + TERRARIUM_OFFSET, 0.0, 65535.996)
    r = np.floor(v / 256.0).astype(np.uint8)
    g = np.floor(v % 256.0).astype(np.uint8)
    b = np.floor((v - np.floor(v)) * 256.0).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def reproyectar_a_4326(
    ruta_entrada: str,
    ruta_salida: str,
    max_pixels: int = 512,
) -> Tuple[Tuple[float, float, float, float], float, int, int]:
    """Reproyecta un DEM a EPSG:4326, remuestrea a max_pixels y retorna bounds (w, s, e, n)."""
    with rasterio.open(ruta_entrada) as src:
        if src.crs is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo DEM no contiene información de sistema de coordenadas (CRS).",
            )
        dst_crs = "EPSG:4326"
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds
        )
        if max(width, height) > max_pixels:
            escala = max_pixels / float(max(width, height))
            new_width = max(1, int(round(width * escala)))
            new_height = max(1, int(round(height * escala)))
            transform = transform * rasterio.Affine.scale(
                width / float(new_width), height / float(new_height)
            )
            width, height = new_width, new_height

        profile = src.profile.copy()
        profile.update(
            {
                "crs": dst_crs,
                "transform": transform,
                "width": width,
                "height": height,
                "driver": "GTiff",
                "count": 1,
                "dtype": "float32",
            }
        )
        with rasterio.open(ruta_salida, "w", **profile) as dst:
            reproject(
                source=rasterio.band(src, 1),
                destination=rasterio.band(dst, 1),
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=dst_crs,
                resampling=Resampling.bilinear,
            )

    with rasterio.open(ruta_salida) as out_ds:
        b = out_ds.bounds
        res_metros = round(abs(float(out_ds.res[0])) * 111320.0, 2)
        return (float(b.left), float(b.bottom), float(b.right), float(b.top)), res_metros, width, height


def _leer_banda_limpia(ruta_tif: str) -> tuple[np.ndarray, np.ndarray]:
    with rasterio.open(ruta_tif) as src:
        data = src.read(1).astype(np.float64)
        nodata = src.nodata
    mask = np.isnan(data)
    if nodata is not None:
        mask = mask | (data == float(nodata))
    validos = data[~mask]
    relleno = float(np.min(validos)) if validos.size > 0 else 0.0
    return np.where(mask, relleno, data), mask


def generar_heightmap(ruta_tif: str, ruta_png: str) -> tuple[float, float]:
    """Genera PNG Mapzen Terrarium RGB y devuelve (elev_min, elev_max)."""
    data_filled, mask = _leer_banda_limpia(ruta_tif)
    validos = data_filled[~mask]
    elev_min = float(np.min(validos)) if validos.size > 0 else 0.0
    elev_max = float(np.max(validos)) if validos.size > 0 else 0.0

    rgb = elevacion_a_terrarium(data_filled)
    rgb[mask] = [0, 0, 0]
    Image.fromarray(rgb, mode="RGB").save(ruta_png)
    return elev_min, elev_max


def generar_textura_y_hillshade(ruta_tif: str, ruta_png: str) -> None:
    """Genera textura hipsométrica con sombreado topográfico (hillshade) en PNG."""
    data_filled, mask = _leer_banda_limpia(ruta_tif)
    vmin = float(np.min(data_filled))
    vmax = float(np.max(data_filled))
    if vmax <= vmin:
        vmax = vmin + 1.0
    norm = (data_filled - vmin) / (vmax - vmin)

    rgb = np.zeros((*data_filled.shape, 3), dtype=np.uint8)
    bajo = norm < 0.25
    medio = (norm >= 0.25) & (norm < 0.65)
    alto = norm >= 0.65
    rgb[bajo] = [72, 138, 120]
    rgb[medio] = [142, 178, 92]
    rgb[alto] = [176, 134, 96]

    dx, dy = np.gradient(data_filled)
    pendiente = np.pi / 2.0 - np.arctan(np.hypot(dx, dy))
    aspecto = np.arctan2(-dx, dy)
    altitud = np.deg2rad(45.0)
    azimut = np.deg2rad(315.0)
    sombra = np.sin(altitud) * np.sin(pendiente) + np.cos(altitud) * np.cos(pendiente) * np.cos(
        azimut - aspecto
    )
    sombra = np.clip((sombra + 1.0) / 2.0, 0.35, 1.0)

    resultado = (rgb.astype(np.float64) * sombra[:, :, None]).astype(np.uint8)
    resultado[mask] = [0, 0, 0]
    Image.fromarray(resultado, mode="RGB").save(ruta_png)


def procesar_dem(ruta_temporal: str, extension: str) -> dict:
    """Procesa un DEM (.tif o .asc) generando archivos optimizados en volumen persistente."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dem_uuid = uuid.uuid4()
    carpeta_dem = UPLOAD_DIR / str(dem_uuid)
    carpeta_dem.mkdir(parents=True, exist_ok=True)

    ruta_original = carpeta_dem / f"original{extension}"
    shutil.copyfile(ruta_temporal, ruta_original)

    ruta_tif = carpeta_dem / "dem_4326.tif"
    ruta_heightmap = carpeta_dem / "heightmap.png"
    ruta_texture = carpeta_dem / "texture.png"

    bounds, res_metros, _, _ = reproyectar_a_4326(str(ruta_original), str(ruta_tif))
    elev_min, elev_max = generar_heightmap(str(ruta_tif), str(ruta_heightmap))
    generar_textura_y_hillshade(str(ruta_tif), str(ruta_texture))

    return {
        "id": dem_uuid,
        "ruta_archivo": str(ruta_original),
        "ruta_heightmap_png": str(ruta_heightmap),
        "ruta_textura_png": str(ruta_texture),
        "resolucion_metros": res_metros,
        "elevacion_min_msnm": round(elev_min, 2),
        "elevacion_max_msnm": round(elev_max, 2),
        "bounds": list(bounds),
    }


def obtener_ruta_heightmap(dem_id: str) -> Path:
    return UPLOAD_DIR / dem_id / "heightmap.png"


def obtener_ruta_texture(dem_id: str) -> Path:
    return UPLOAD_DIR / dem_id / "texture.png"


def eliminar_archivos_dem(dem_id: str) -> None:
    carpeta = UPLOAD_DIR / dem_id
    if carpeta.exists():
        shutil.rmtree(carpeta, ignore_errors=True)
