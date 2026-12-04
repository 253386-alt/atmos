"""Endpoint de generación de mapas de contaminación interpolados (RF-06)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.usuario import Usuario
from app.schemas.interpolacion import InterpolacionRequest, InterpolacionResponse
from app.services.interpolacion_service import ejecutar_interpolacion_desde_bd

router = APIRouter()


@router.post("/interpolar", response_model=InterpolacionResponse)
async def interpolar_mapa(
    request: InterpolacionRequest,
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InterpolacionResponse:
    """Ejecuta interpolación espacial IDW o Kriging diferenciando datos medidos y estimados."""
    return await ejecutar_interpolacion_desde_bd(db, request)
