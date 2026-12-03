"""Endpoints de gestión y entrega de Modelos Digitales de Elevación 3D (RF-02)."""

from pathlib import Path
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from geoalchemy2 import WKTElement
from shapely.geometry import box
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.geografia import ModeloDEM
from app.models.usuario import Usuario
from app.services.dem_service import (
    eliminar_archivos_dem,
    obtener_ruta_heightmap,
    obtener_ruta_texture,
    procesar_dem,
)

router = APIRouter()

ELEVATION_DECODER = {
    "rScaler": 256,
    "gScaler": 1,
    "bScaler": 0.00390625,
    "offset": -32768,
}


def _serializar_dem(d: ModeloDEM) -> dict:
    return {
        "id": str(d.id),
        "nombre": d.nombre,
        "zona_id": str(d.zona_id) if d.zona_id else None,
        "formato": d.formato,
        "resolucion_metros": float(d.resolucion_metros) if d.resolucion_metros is not None else None,
        "elevacion_min_msnm": float(d.elevacion_min_msnm) if d.elevacion_min_msnm is not None else None,
        "elevacion_max_msnm": float(d.elevacion_max_msnm) if d.elevacion_max_msnm is not None else None,
        "bounds": [
            float(d.bbox_oeste),
            float(d.bbox_sur),
            float(d.bbox_este),
            float(d.bbox_norte),
        ],
        "heightmap_url": f"/api/v1/dem/{d.id}/heightmap.png",
        "texture_url": f"/api/v1/dem/{d.id}/texture.png" if d.ruta_textura_png else None,
        "elevation_decoder": ELEVATION_DECODER,
        "creado_en": d.creado_en,
    }


@router.get("")
async def listar_dems(
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Lista los modelos DEM procesados con sus bounds y URLs Terrarium PNG."""
    result = await db.execute(select(ModeloDEM).order_by(ModeloDEM.creado_en.desc()))
    return [_serializar_dem(d) for d in result.scalars().all()]


@router.post("/subir", status_code=status.HTTP_201_CREATED)
async def subir_archivo_dem(
    file: UploadFile = File(...),
    nombre: Optional[str] = Form(default=None),
    zona_id: Optional[uuid.UUID] = Form(default=None),
    current_user: Usuario = Depends(
        require_roles("administrador", "analista_ambiental")
    ),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Sube un archivo .tif o .asc, lo reproyecta a EPSG:4326 y genera PNG Terrarium."""
    filename = file.filename or ""
    lower = filename.lower()
    if lower.endswith((".tif", ".tiff")):
        ext = ".tif"
        formato = "GeoTIFF"
    elif lower.endswith(".asc"):
        ext = ".asc"
        formato = "ASCII_GRID"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Solo se permiten archivos .tif o .asc.",
        )

    contenido = await file.read()
    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo DEM está vacío.",
        )

    tmp_dir = Path(settings.UPLOAD_DIR) / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    ruta_temporal = tmp_dir / f"{uuid.uuid4()}{ext}"

    try:
        ruta_temporal.write_bytes(contenido)
        meta = procesar_dem(str(ruta_temporal), ext)
    finally:
        if ruta_temporal.exists():
            ruta_temporal.unlink()

    west, south, east, north = meta["bounds"]
    modelo = ModeloDEM(
        id=meta["id"],
        zona_id=zona_id,
        nombre=(nombre or filename).strip(),
        ruta_archivo=meta["ruta_archivo"],
        ruta_heightmap_png=meta["ruta_heightmap_png"],
        ruta_textura_png=meta["ruta_textura_png"],
        formato=formato,
        resolucion_metros=meta["resolucion_metros"],
        elevacion_min_msnm=meta["elevacion_min_msnm"],
        elevacion_max_msnm=meta["elevacion_max_msnm"],
        bbox_oeste=west,
        bbox_sur=south,
        bbox_este=east,
        bbox_norte=north,
        bbox=WKTElement(box(west, south, east, north).wkt, srid=4326),
        subido_por=current_user.id,
    )
    db.add(modelo)
    await db.commit()
    await db.refresh(modelo)
    return _serializar_dem(modelo)


def _validar_uuid(dem_id: str) -> str:
    try:
        return str(uuid.UUID(dem_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Identificador de DEM inválido.",
        ) from exc


@router.get("/{dem_id}/heightmap.png")
async def obtener_heightmap(dem_id: str) -> FileResponse:
    """Entrega la imagen PNG Terrarium RGB para Deck.gl TerrainLayer."""
    dem_uuid = _validar_uuid(dem_id)
    ruta = obtener_ruta_heightmap(dem_uuid)
    if not ruta.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Heightmap no encontrado para el DEM {dem_id}.",
        )
    return FileResponse(str(ruta), media_type="image/png")


@router.get("/{dem_id}/texture.png")
async def obtener_texture(dem_id: str) -> FileResponse:
    """Entrega la textura hipsométrica con sombreado para Deck.gl TerrainLayer."""
    dem_uuid = _validar_uuid(dem_id)
    ruta = obtener_ruta_texture(dem_uuid)
    if not ruta.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Textura no encontrada para el DEM {dem_id}.",
        )
    return FileResponse(str(ruta), media_type="image/png")


@router.delete("/{dem_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_dem_endpoint(
    dem_id: str,
    _: Usuario = Depends(require_roles("administrador", "analista_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Elimina un modelo DEM de la base de datos y sus archivos en disco."""
    dem_uuid = uuid.UUID(_validar_uuid(dem_id))
    result = await db.execute(select(ModeloDEM.id).where(ModeloDEM.id == dem_uuid))
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El DEM con id {dem_id} no existe.",
        )
    await db.execute(delete(ModeloDEM).where(ModeloDEM.id == dem_uuid))
    await db.commit()
    eliminar_archivos_dem(str(dem_uuid))
