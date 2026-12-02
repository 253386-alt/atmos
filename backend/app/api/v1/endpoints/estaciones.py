"""Endpoints CRUD, activación e historial de estaciones de monitoreo (RF-03)."""

from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.estacion import Estacion, HistorialEstacion
from app.models.geografia import ZonaEstudio
from app.models.medicion import MedicionContaminante, MedicionMeteorologica
from app.models.usuario import Usuario
from app.schemas.estacion import (
    EstacionCreate,
    EstacionEstadoUpdate,
    EstacionHistorialResponse,
    EstacionOut,
    EstacionUpdate,
    HistorialEstacionOut,
)

router = APIRouter(prefix="/estaciones", tags=["Estaciones"])


async def _get_estacion_or_404(estacion_id: uuid.UUID, db: AsyncSession) -> Estacion:
    result = await db.execute(select(Estacion).where(Estacion.id == estacion_id))
    estacion = result.scalar_one_or_none()
    if estacion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación de monitoreo no encontrada.",
        )
    return estacion


async def _validate_zona_exists(zona_id: Optional[uuid.UUID], db: AsyncSession) -> None:
    if zona_id is None:
        return
    res = await db.execute(select(ZonaEstudio.id).where(ZonaEstudio.id == zona_id))
    if res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La zona de estudio especificada no existe.",
        )


@router.get("", response_model=list[EstacionOut])
async def listar_estaciones(
    activa: Optional[bool] = Query(default=None),
    zona_id: Optional[uuid.UUID] = Query(default=None),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[EstacionOut]:
    """Lista las estaciones registradas con filtros opcionales por estado y zona."""
    stmt = select(Estacion).order_by(Estacion.nombre.asc())
    if activa is not None:
        stmt = stmt.where(Estacion.activa == activa)
    if zona_id is not None:
        stmt = stmt.where(Estacion.zona_id == zona_id)

    result = await db.execute(stmt)
    return [EstacionOut.model_validate(e) for e in result.scalars().all()]


@router.get("/{estacion_id}", response_model=EstacionOut)
async def obtener_estacion(
    estacion_id: uuid.UUID,
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EstacionOut:
    """Obtiene el detalle de una estación por su UUID."""
    estacion = await _get_estacion_or_404(estacion_id, db)
    return EstacionOut.model_validate(estacion)


@router.post("", response_model=EstacionOut, status_code=status.HTTP_201_CREATED)
async def crear_estacion(
    payload: EstacionCreate,
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> EstacionOut:
    """Registra una nueva estación de monitoreo con geometría PointZ automática."""
    codigo_norm = payload.codigo.strip().upper()
    dup = await db.execute(select(Estacion.id).where(Estacion.codigo == codigo_norm))
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya existe una estación con el código '{codigo_norm}'.",
        )

    await _validate_zona_exists(payload.zona_id, db)

    estacion = Estacion(
        codigo=codigo_norm,
        nombre=payload.nombre.strip(),
        descripcion=payload.descripcion,
        ubicacion_texto=payload.ubicacion_texto,
        latitud=payload.latitud,
        longitud=payload.longitud,
        elevacion_msnm=payload.elevacion_msnm,
        zona_id=payload.zona_id,
        activa=True,
        creado_por=current_user.id,
    )
    db.add(estacion)
    await db.flush()

    db.add(
        HistorialEstacion(
            estacion_id=estacion.id,
            accion="CREACION",
            detalle=f"Estación '{estacion.nombre}' ({codigo_norm}) registrada.",
            usuario_id=current_user.id,
        )
    )
    await db.commit()
    await db.refresh(estacion)
    return EstacionOut.model_validate(estacion)


@router.put("/{estacion_id}", response_model=EstacionOut)
async def actualizar_estacion(
    estacion_id: uuid.UUID,
    payload: EstacionUpdate,
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> EstacionOut:
    """Actualiza datos descriptivos o coordenadas de una estación existente."""
    estacion = await _get_estacion_or_404(estacion_id, db)

    if payload.codigo is not None:
        codigo_norm = payload.codigo.strip().upper()
        dup = await db.execute(
            select(Estacion.id).where(
                Estacion.codigo == codigo_norm, Estacion.id != estacion_id
            )
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El código '{codigo_norm}' ya pertenece a otra estación.",
            )
        estacion.codigo = codigo_norm

    if payload.zona_id is not None:
        await _validate_zona_exists(payload.zona_id, db)
        estacion.zona_id = payload.zona_id

    for field in (
        "nombre",
        "descripcion",
        "ubicacion_texto",
        "latitud",
        "longitud",
        "elevacion_msnm",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(estacion, field, value.strip() if isinstance(value, str) else value)

    db.add(
        HistorialEstacion(
            estacion_id=estacion.id,
            accion="EDICION",
            detalle="Actualización de metadatos o ubicación de la estación.",
            usuario_id=current_user.id,
        )
    )
    await db.commit()
    await db.refresh(estacion)
    return EstacionOut.model_validate(estacion)


@router.patch("/{estacion_id}/estado", response_model=EstacionOut)
async def cambiar_estado_estacion(
    estacion_id: uuid.UUID,
    payload: EstacionEstadoUpdate,
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> EstacionOut:
    """Activa o desactiva una estación conservando su historial."""
    estacion = await _get_estacion_or_404(estacion_id, db)
    estacion.activa = payload.activa

    accion = "ACTIVACION" if payload.activa else "DESACTIVACION"
    detalle_default = (
        "Estación activada para monitoreo."
        if payload.activa
        else "Estación desactivada temporalmente."
    )
    db.add(
        HistorialEstacion(
            estacion_id=estacion.id,
            accion=accion,
            detalle=payload.detalle or detalle_default,
            usuario_id=current_user.id,
        )
    )
    await db.commit()
    await db.refresh(estacion)
    return EstacionOut.model_validate(estacion)


@router.get("/{estacion_id}/historial", response_model=EstacionHistorialResponse)
async def obtener_historial_estacion(
    estacion_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=200),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EstacionHistorialResponse:
    """Devuelve la bitácora de eventos y las últimas mediciones de la estación."""
    estacion = await _get_estacion_or_404(estacion_id, db)

    eventos_res = await db.execute(
        select(HistorialEstacion)
        .where(HistorialEstacion.estacion_id == estacion_id)
        .order_by(HistorialEstacion.fecha_hora.desc())
        .limit(limit)
    )
    eventos = [
        HistorialEstacionOut.model_validate(ev) for ev in eventos_res.scalars().all()
    ]

    cont_res = await db.execute(
        select(MedicionContaminante)
        .where(MedicionContaminante.estacion_id == estacion_id)
        .order_by(MedicionContaminante.fecha_hora.desc())
        .limit(limit)
    )
    ultimas_contaminantes = [
        {
            "id": m.id,
            "fecha_hora": m.fecha_hora.isoformat(),
            "contaminante": m.contaminante,
            "valor": float(m.valor),
            "unidad": m.unidad,
            "origen_dato": m.origen_dato,
            "tipo_dato": "medido",
        }
        for m in cont_res.scalars().all()
    ]

    met_res = await db.execute(
        select(MedicionMeteorologica)
        .where(MedicionMeteorologica.estacion_id == estacion_id)
        .order_by(MedicionMeteorologica.fecha_hora.desc())
        .limit(limit)
    )
    ultimas_meteorologia = [
        {
            "id": m.id,
            "fecha_hora": m.fecha_hora.isoformat(),
            "temperatura_c": float(m.temperatura_c) if m.temperatura_c is not None else None,
            "velocidad_viento": float(m.velocidad_viento)
            if m.velocidad_viento is not None
            else None,
            "unidad_viento": m.unidad_viento,
            "direccion_viento_grados": float(m.direccion_viento_grados)
            if m.direccion_viento_grados is not None
            else None,
            "direccion_cardinal": m.direccion_cardinal,
        }
        for m in met_res.scalars().all()
    ]

    return EstacionHistorialResponse(
        estacion=EstacionOut.model_validate(estacion),
        eventos=eventos,
        ultimas_contaminantes=ultimas_contaminantes,
        ultimas_meteorologia=ultimas_meteorologia,
    )
