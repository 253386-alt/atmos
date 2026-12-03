from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, delete
from fastapi.responses import FileResponse
import shutil
from pathlib import Path
from app.core.config import settings

UPLOAD_DIR = Path(settings.UPLOAD_DIR)

from app.core.database import get_db
from app.models.modelos_dem import ModelosDEM
from app.services.dem_service import (
    subir_dem, obtener_ruta_dem, obtener_ruta_heightmap,
    obtener_ruta_texture, eliminar_dem
)

router = APIRouter()

@router.get("/", tags=["dem"])
async def listar_dems(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelosDEM))
    dems = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "nombre": d.nombre,
            "bounds": d.bounds,
            "width": d.width,
            "height": d.height,
            "elevacion_min_msnm": d.elevacion_min_msnm,
            "elevacion_max_msnm": d.elevacion_max_msnm,
            "srid": d.srid,
            "heightmap_url": d.heightmap_url,
            "texture_url": d.texture_url,
            "creado_en": d.creado_en,
        }
        for d in dems
    ]

@router.post("/subir", status_code=status.HTTP_201_CREATED, tags=["dem"])
async def subir_archivo_dem(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    filename = file.filename or ""
    if not (filename.lower().endswith(".tif") or filename.lower().endswith(".asc")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Solo se permiten archivos .tif o .asc"
        )

    contenido = await file.read()
    dem_id_temp = str(__import__("uuid").uuid4())
    ruta_temporal = UPLOAD_DIR / f"temp_{dem_id_temp}_{filename}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    try:
        with open(ruta_temporal, "wb") as f:
            f.write(contenido)

        metadatos = subir_dem(filename, str(ruta_temporal), filename)

        stmt = insert(ModelosDEM).values(
            id=metadatos["id"],
            nombre=metadatos["nombre"],
            bounds=metadatos["bounds"],
            width=metadatos["width"],
            height=metadatos["height"],
            elevacion_min_msnm=metadatos["elevacion_min_msnm"],
            elevacion_max_msnm=metadatos["elevacion_max_msnm"],
            srid=metadatos["srid"],
            heightmap_url=metadatos["heightmap_url"],
            texture_url=metadatos["texture_url"],
        )
        await db.execute(stmt)
        await db.commit()

        return metadatos
    finally:
        if ruta_temporal.exists():
            ruta_temporal.unlink()

@router.get("/{dem_id}/heightmap.png", tags=["dem"])
async def obtener_heightmap(dem_id: str):
    ruta = obtener_ruta_heightmap(dem_id)
    if not ruta.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Heightmap no encontrado para el DEM {dem_id}"
        )
    return FileResponse(str(ruta), media_type="image/png")


@router.get("/{dem_id}/texture.png", tags=["dem"])
async def obtener_texture(dem_id: str):
    ruta = obtener_ruta_texture(dem_id)
    if not ruta.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Textura no encontrada para el DEM {dem_id}"
        )
    return FileResponse(str(ruta), media_type="image/png")


@router.delete("/{dem_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["dem"])
async def eliminar_dem_endpoint(dem_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ModelosDEM).where(ModelosDEM.id == dem_id))
    dem = result.scalar_one_or_none()
    if not dem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El DEM con id {dem_id} no existe."
        )
    eliminado = eliminar_dem(dem_id)
    if not eliminado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontraron archivos del DEM {dem_id} en disco."
        )
    await db.execute(delete(ModelosDEM).where(ModelosDEM.id == dem_id))
    await db.commit()
    return None
