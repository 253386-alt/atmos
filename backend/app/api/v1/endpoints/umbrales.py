"""Endpoints para consultar y configurar umbrales de contaminación (RF-04.10, RF-07.2)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.umbral import UmbralConfiguracion
from app.models.usuario import Usuario
from app.schemas.common import ContaminanteLiteral
from app.schemas.umbral import UmbralOut, UmbralUpdate

router = APIRouter(prefix="/umbrales", tags=["Umbrales"])


@router.get("", response_model=list[UmbralOut])
async def listar_umbrales(
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UmbralOut]:
    """Lista la configuración de rangos y niveles de alerta para todos los contaminantes."""
    res = await db.execute(select(UmbralConfiguracion).order_by(UmbralConfiguracion.id.asc()))
    return [UmbralOut.model_validate(u) for u in res.scalars().all()]


@router.patch("/{contaminante}", response_model=UmbralOut)
async def actualizar_umbral(
    contaminante: ContaminanteLiteral,
    payload: UmbralUpdate,
    current_user: Usuario = Depends(require_roles("administrador")),
    db: AsyncSession = Depends(get_db),
) -> UmbralOut:
    """Actualiza rangos válidos o niveles de alerta de un contaminante (solo administrador)."""
    res = await db.execute(
        select(UmbralConfiguracion).where(
            UmbralConfiguracion.contaminante == contaminante
        )
    )
    umbral = res.scalar_one_or_none()
    if umbral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe configuración de umbral para '{contaminante}'.",
        )

    r_min = payload.rango_min_valido if payload.rango_min_valido is not None else umbral.rango_min_valido
    r_max = payload.rango_max_valido if payload.rango_max_valido is not None else umbral.rango_max_valido
    n_mod = payload.nivel_moderado if payload.nivel_moderado is not None else umbral.nivel_moderado
    n_alt = payload.nivel_alto if payload.nivel_alto is not None else umbral.nivel_alto
    n_cri = payload.nivel_critico if payload.nivel_critico is not None else umbral.nivel_critico

    if not (r_min <= n_mod < n_alt < n_cri <= r_max):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Los umbrales deben cumplir el orden estricto: "
                "rango_min_valido <= nivel_moderado < nivel_alto < nivel_critico <= rango_max_valido."
            ),
        )

    umbral.rango_min_valido = r_min
    umbral.rango_max_valido = r_max
    umbral.nivel_moderado = n_mod
    umbral.nivel_alto = n_alt
    umbral.nivel_critico = n_cri
    umbral.actualizado_por = current_user.id

    await db.commit()
    await db.refresh(umbral)
    return UmbralOut.model_validate(umbral)
