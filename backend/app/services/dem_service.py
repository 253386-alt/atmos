import os
import uuid
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from PIL import Image

from app.core.config import settings

UPLOAD_DIR = Path(settings.UPLOAD_DIR)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

TERRARIUM_OFFSET = 32768


def elevacion_a_terrarium(z: np.ndarray) -> np.ndarray:
    """Codifica elevación en Mapzen Terrarium RGB."""
    v = z.astype(np.float64) + TERRARIUM_OFFSET
    r = np.floor(v / 256).astype(np.uint8)
    g = np.floor(v % 256).astype(np.uint8)
    b = np.floor((v - np.floor(v)) * 256).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def terrarium_a_elevacion(rgb: np.ndarray) -> np.ndarray:
    """Decodifica Mapzen Terrarium RGB a elevación."""
    v = (rgb[:, :, 0].astype(np.float64) * 256) + rgb[:, :, 1].astype(np.float64) + (rgb[:, :, 2].astype(np.float64) / 256)
    return v - TERRARIUM_OFFSET


def reproyectar_a_4326(ruta_entrada: str, ruta_salida: str, max_pixels: int = 512) -> Tuple[Tuple[float, float, float, float], int, int]:
    """Reproyecta un raster a EPSG:4326, resamplea a max_pixels y guarda como GeoTIFF."""
    with rasterio.open(ruta_entrada) as src:
        dst_crs = "EPSG:4326"
        transform, width, height = rasterio.warp.calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds,
            resolution=None
        )
        if max(width, height) > max_pixels:
            escala = max_pixels / max(width, height)
            width = int(width * escala)
            height = int(height * escala)
            transform = transform * src.transform.scale(
                (src.width / width), (src.height / height)
            )
        profile = src.profile.copy()
        profile.update({
            "crs": dst_crs,
            "transform": transform,
            "width": width,
            "height": height,
            "driver": "GTiff",
            "count": 1,
            "dtype": "float32",
        })
        with rasterio.open(ruta_salida, "w", **profile) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=dst_crs,
                    resampling=Resampling.average,
                )
        bounds = transform * (0, 0), transform * (width, height)
        west, south = bounds[0]
        east, north = bounds[1]
        return (west, south, east, north), width, height


def generar_textura_y_hillshade(ruta_tif: str, ruta_png: str) -> None:
    """Genera textura hipsométrica + hillshade como PNG."""
    with rasterio.open(ruta_tif) as src:
        data = src.read(1).astype(np.float64)
        transform = src.transform
    mask = np.isnan(data) | (data == src.nodata)
    data_filled = np.where(mask, np.nanmin(data), data)

    # Normalizar para colormap hipsométrico
    vmin, vmax = np.nanmin(data_filled), np.nanmax(data_filled)
    if vmax == vmin:
        vmax = vmin + 1
    normalizado = (data_filled - vmin) / (vmax - vmin)

    # Colormap simple: azul (agua) -> verde -> amarillo -> marrón -> blanco (nieve)
    rgb = np.zeros((*data_filled.shape, 3), dtype=np.uint8)
    agua = normalizado < 0.25
    tierra = (normalizado >= 0.25) & (normalizado < 0.6)
    alto = normalizado >= 0.6
    rgb[agua] = [0, 100, 200]
    rgb[tierra] = [34, 139, 34]
    rgb[alto] = [139, 69, 19]

    # Hillshade simple con numpy.gradient
    dx, dy = np.gradient(data_filled)
    azimut = np.deg2rad(315)
    altitud = np.deg2rad(45)
    sombra = np.sin(altitud) * np.sin(np.arctan2(dy, dx)) + np.cos(altitud) * np.cos(np.arctan2(dy, dx))
    sombra = np.clip((sombra + 1) / 2, 0, 1)

    # Combinar textura con sombra
    resultado = (rgb.astype(np.float64) * sombra[:, :, None]).astype(np.uint8)
    resultado[mask] = [0, 0, 0]

    Image.fromarray(resultado, mode="RGB").save(ruta_png)


def generar_heightmap(ruta_tif: str, ruta_png: str, bounds: Tuple[float, float, float, float]) -> None:
    """Genera PNG con codificación Mapzen Terrarium RGB."""
    with rasterio.open(ruta_tif) as src:
        data = src.read(1).astype(np.float64)
    mask = np.isnan(data)
    data_filled = np.where(mask, 0, data)
    rgb = elevacion_a_terrarium(data_filled)
    rgb[mask] = [0, 0, 0]
    Image.fromarray(rgb, mode="RGB").save(ruta_png)


def subir_dem(archivo_subido_nombre: str, ruta_temporal: str, nombre_original: str) -> dict:
    """Procesa un archivo DEM subido: reproyecta, genera heightmap y texture, retorna metadatos."""
    dem_id = str(uuid.uuid4())
    carpeta_dem = UPLOAD_DIR / dem_id
    carpeta_dem.mkdir(parents=True, exist_ok=True)

    ruta_tif_procesado = carpeta_dem / "dem_4326.tif"
    ruta_heightmap = carpeta_dem / "heightmap.png"
    ruta_texture = carpeta_dem / "texture.png"

    bounds, width, height = reproyectar_a_4326(ruta_temporal, str(ruta_tif_procesado))

    generar_heightmap(str(ruta_tif_procesado), str(ruta_heightmap), bounds)
    generar_textura_y_hillshade(str(ruta_tif_procesado), str(ruta_texture))

    with rasterio.open(ruta_tif_procesado) as src:
        elev_min = float(np.nanmin(src.read(1)))
        elev_max = float(np.nanmax(src.read(1)))

    return {
        "id": dem_id,
        "nombre": nombre_original,
        "bounds": list(bounds),
        "width": width,
        "height": height,
        "elevacion_min_msnm": elev_min,
        "elevacion_max_msnm": elev_max,
        "srid": 4326,
        "heightmap_url": f"/api/v1/dem/{dem_id}/heightmap.png",
        "texture_url": f"/api/v1/dem/{dem_id}/texture.png",
    }


def obtener_ruta_dem(dem_id: str) -> Path:
    return UPLOAD_DIR / dem_id / "dem_4326.tif"


def obtener_ruta_heightmap(dem_id: str) -> Path:
    return UPLOAD_DIR / dem_id / "heightmap.png"


def obtener_ruta_texture(dem_id: str) -> Path:
    return UPLOAD_DIR / dem_id / "texture.png"


def eliminar_dem(dem_id: str) -> bool:
    carpeta = UPLOAD_DIR / dem_id
    if carpeta.exists():
        import shutil
        shutil.rmtree(carpeta)
        return True
    return False
