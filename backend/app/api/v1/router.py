"""Router modular v1 de AtmosMap (Módulo A + Módulo B)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints import (
    analitica,
    auth,
    dem,
    estaciones,
    geografia,
    interpolacion,
    mediciones,
    umbrales,
    usuarios,
)
from app.core.database import get_db

api_v1_router = APIRouter()


@api_v1_router.get("/health", tags=["Sistema"])
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    """Verifica conectividad con PostgreSQL y PostGIS."""
    try:
        res = await db.execute(text("SELECT PostGIS_Version();"))
        postgis_ver = res.scalar_one()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Error de conexión con la base de datos: {exc}",
        ) from exc

    return {"status": "ok", "postgis": postgis_ver}


# Módulo A — Ryoko (Seguridad, Estaciones, Ingesta, Meteorología y Umbrales)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(usuarios.router)
api_v1_router.include_router(estaciones.router)
api_v1_router.include_router(mediciones.router)
api_v1_router.include_router(umbrales.router)

# Módulo B — Nafate (Geografía, DEM 3D, Interpolación y Analítica)
api_v1_router.include_router(geografia.router)
api_v1_router.include_router(dem.router, prefix="/dem", tags=["DEM 3D"])
api_v1_router.include_router(interpolacion.router, prefix="/mapas", tags=["Mapas e Interpolación"])
api_v1_router.include_router(analitica.router, prefix="/analitica", tags=["Analítica"])
