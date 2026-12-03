from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import datetime
from uuid import UUID

from app.core.database import get_db
from app.schemas.analitica import (
    ZonasCriticasResponse,
    CompararResponse,
    RegistroCorrelacionMeteo,
)
from app.services.analitica_service import (
    obtener_zonas_criticas,
    obtener_comparar,
    obtener_correlacion_meteo,
)

router = APIRouter()

@router.get("/zonas-criticas", response_model=ZonasCriticasResponse, tags=["analitica"])
async def zonas_criticas(
    contaminante: str = Query(..., description="Contaminante a analizar (PM2.5, PM10, NO2, SO2, CO, O3)"),
    fecha_inicio: Optional[datetime] = Query(None, description="Fecha inicio ISO 8601"),
    fecha_fin: Optional[datetime] = Query(None, description="Fecha fin ISO 8601"),
    zona_id: Optional[UUID] = Query(None, description="ID de zona de estudio"),
    db: AsyncSession = Depends(get_db),
):
    """RF-07: Estadísticas, ranking y puntos críticos por contaminante."""
    resultado = await obtener_zonas_criticas(db, contaminante, fecha_inicio, fecha_fin, zona_id)
    return resultado

@router.get("/comparar", response_model=CompararResponse, tags=["analitica"])
async def comparar_temporal(
    contaminante: str = Query(..., description="Contaminante a comparar"),
    fecha_inicio: datetime = Query(..., description="Fecha inicio ISO 8601"),
    fecha_fin: datetime = Query(..., description="Fecha fin ISO 8601"),
    granularidad: str = Query("dia", description="dia, semana, mes o ano"),
    db: AsyncSession = Depends(get_db),
):
    """RF-07: Comparación temporal con date_trunc (día/semana/mes/año)."""
    resultado = await obtener_comparar(db, contaminante, fecha_inicio, fecha_fin, granularidad)
    return resultado

@router.get("/correlacion-meteo", response_model=List[RegistroCorrelacionMeteo], tags=["analitica"])
async def correlacion_meteorologica(
    estacion_id: Optional[UUID] = Query(None, description="ID de estación (opcional)"),
    fecha_inicio: Optional[datetime] = Query(None, description="Fecha inicio ISO 8601"),
    fecha_fin: Optional[datetime] = Query(None, description="Fecha fin ISO 8601"),
    limite: int = Query(500, ge=1, le=5000, description="Máximo de registros"),
    db: AsyncSession = Depends(get_db),
):
    """RF-08: JOIN temporal contaminantes ↔ meteorología por estación."""
    resultado = await obtener_correlacion_meteo(db, estacion_id, fecha_inicio, fecha_fin, limite)
    return resultado
