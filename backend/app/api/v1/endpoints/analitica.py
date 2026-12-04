"""Endpoints de analítica de zonas críticas, comparación temporal y correlación meteorológica (RF-07, RF-08)."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.usuario import Usuario
from app.schemas.analitica import (
    CompararResponse,
    RegistroCorrelacionMeteo,
    ZonasCriticasResponse,
)
from app.schemas.common import ContaminanteLiteral
from app.services.analitica_service import (
    obtener_comparar,
    obtener_correlacion_meteo,
    obtener_zonas_criticas,
)

router = APIRouter()


@router.get("/zonas-criticas", response_model=ZonasCriticasResponse)
async def zonas_criticas(
    contaminante: ContaminanteLiteral = Query(...),
    fecha_inicio: Optional[datetime] = Query(default=None),
    fecha_fin: Optional[datetime] = Query(default=None),
    zona_id: Optional[UUID] = Query(default=None),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ZonasCriticasResponse:
    """RF-07: Estadísticas, ranking de estaciones y puntos críticos por contaminante."""
    data = await obtener_zonas_criticas(db, contaminante, fecha_inicio, fecha_fin, zona_id)
    return ZonasCriticasResponse(**data)


@router.get("/comparar", response_model=CompararResponse)
async def comparar_temporal(
    contaminante: ContaminanteLiteral = Query(...),
    fecha_inicio: datetime = Query(...),
    fecha_fin: datetime = Query(...),
    granularidad: str = Query(default="dia"),
    estacion_id: Optional[UUID] = Query(default=None),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CompararResponse:
    """RF-08: Comparación temporal con date_trunc (dia, semana, mes, anio)."""
    data = await obtener_comparar(
        db, contaminante, fecha_inicio, fecha_fin, granularidad, estacion_id
    )
    return CompararResponse(**data)


@router.get("/correlacion-meteo", response_model=list[RegistroCorrelacionMeteo])
async def correlacion_meteorologica(
    contaminante: Optional[ContaminanteLiteral] = Query(default=None),
    estacion_id: Optional[UUID] = Query(default=None),
    fecha_inicio: Optional[datetime] = Query(default=None),
    fecha_fin: Optional[datetime] = Query(default=None),
    limite: int = Query(default=500, ge=1, le=5000),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[RegistroCorrelacionMeteo]:
    """RF-05.7: JOIN temporal contaminantes <-> meteorología por estación."""
    data = await obtener_correlacion_meteo(
        db, contaminante, estacion_id, fecha_inicio, fecha_fin, limite
    )
    return [RegistroCorrelacionMeteo(**row) for row in data]
