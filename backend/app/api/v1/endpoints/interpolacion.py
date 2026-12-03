from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.core.database import get_db
from app.schemas.interpolacion import (
    InterpolacionRequest,
    ResultadoInterpolacion,
    MetodoInterpolacion,
)
from app.services.interpolacion_service import ejecutar_interpolacion

router = APIRouter()

@router.post("/interpolar", response_model=ResultadoInterpolacion, tags=["mapas"])
async def interpolar_mapa(
    request: InterpolacionRequest,
    db: AsyncSession = Depends(get_db),
):
    """Endpoint RF-06: Interpolacion espacial IDW o Kriging Ordinario."""

    # Convertir estaciones a diccionarios para el servicio
    estaciones_validas = []
    for est in request.estaciones:
        estaciones_validas.append({
            "id": str(est.id),
            "nombre": est.nombre or "",
            "latitud": est.latitud,
            "longitud": est.longitud,
            "valor": est.valor,
            "unidad": est.unidad or "ug/m3",
            "fecha_hora": est.fecha_hora,
        })

    if len(estaciones_validas) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Se requieren al menos 3 estaciones para interpolar. ",
                f"Se enviaron {len(estaciones_validas)}.",
            )
        )

    # Poligono de zona si se proporciona
    poligono_zona = None
    if request.zona_id and request.poligono_zona:
        poligono_zona = [(float(p.longitud), float(p.latitud)) for p in request.poligono_zona]

    # Ejecutar interpolacion
    try:
        resultado = ejecutar_interpolacion(
            estaciones=estaciones_validas,
            contaminante=request.contaminante,
            metodo=request.metodo,
            resolucion_malla=request.resolucion_malla,
            potencia_idw=request.potencia_idw,
            modelo_variograma=request.modelo_variograma,
            poligono_zona=poligono_zona,
            umbrales=None,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error durante la interpolacion: {str(e)}"
        )

    return resultado
