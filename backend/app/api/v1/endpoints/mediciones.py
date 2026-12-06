"""Endpoints de ingesta manual, masiva y consulta de contaminantes y meteorología (RF-04, RF-05)."""

from datetime import datetime
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.estacion import Estacion
from app.models.medicion import MedicionContaminante, MedicionMeteorologica
from app.models.umbral import UmbralConfiguracion
from app.models.usuario import Usuario
from app.schemas.common import ContaminanteLiteral, MessageResponse
from app.schemas.medicion import (
    ImportacionResponse,
    MedicionContaminanteCreate,
    MedicionContaminanteOut,
    MedicionContaminanteUpdate,
    MedicionMeteorologicaCreate,
    MedicionMeteorologicaOut,
    MedicionMeteorologicaUpdate,
)
from app.services.ingesta_service import (
    grados_a_cardinal,
    procesar_archivo_mediciones,
    validar_rango_umbral,
)

router = APIRouter(prefix="/mediciones", tags=["Mediciones e Ingesta"])


async def _ensure_estacion_exists(estacion_id: uuid.UUID, db: AsyncSession) -> None:
    res = await db.execute(select(Estacion.id).where(Estacion.id == estacion_id))
    if res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Estación de monitoreo no encontrada.",
        )


@router.get("/contaminantes", response_model=list[MedicionContaminanteOut])
async def listar_mediciones_contaminantes(
    estacion_id: Optional[uuid.UUID] = Query(default=None),
    contaminante: Optional[ContaminanteLiteral] = Query(default=None),
    fecha_inicio: Optional[datetime] = Query(default=None),
    fecha_fin: Optional[datetime] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MedicionContaminanteOut]:
    """Consulta mediciones reales de contaminantes con filtros opcionales."""
    stmt = (
        select(MedicionContaminante)
        .order_by(MedicionContaminante.fecha_hora.desc())
        .limit(limit)
        .offset(offset)
    )
    if estacion_id is not None:
        stmt = stmt.where(MedicionContaminante.estacion_id == estacion_id)
    if contaminante is not None:
        stmt = stmt.where(MedicionContaminante.contaminante == contaminante)
    if fecha_inicio is not None:
        stmt = stmt.where(MedicionContaminante.fecha_hora >= fecha_inicio)
    if fecha_fin is not None:
        stmt = stmt.where(MedicionContaminante.fecha_hora <= fecha_fin)

    res = await db.execute(stmt)
    return [MedicionContaminanteOut.model_validate(m) for m in res.scalars().all()]


@router.post(
    "/contaminantes",
    response_model=MedicionContaminanteOut,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_medicion_contaminante(
    payload: MedicionContaminanteCreate,
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MedicionContaminanteOut:
    """Registra una medición manual validando contra los umbrales configurados."""
    await _ensure_estacion_exists(payload.estacion_id, db)

    umbral_res = await db.execute(
        select(UmbralConfiguracion).where(
            UmbralConfiguracion.contaminante == payload.contaminante
        )
    )
    umbral = umbral_res.scalar_one_or_none()
    if umbral is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No hay umbral configurado para '{payload.contaminante}'.",
        )

    try:
        valor_canonico = validar_rango_umbral(
            contaminante=payload.contaminante,
            valor=payload.valor,
            unidad=payload.unidad,
            umbral=umbral,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    dup = await db.execute(
        select(MedicionContaminante.id).where(
            MedicionContaminante.estacion_id == payload.estacion_id,
            MedicionContaminante.fecha_hora == payload.fecha_hora,
            MedicionContaminante.contaminante == payload.contaminante,
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una medición para esa estación, fecha_hora y contaminante.",
        )

    medicion = MedicionContaminante(
        estacion_id=payload.estacion_id,
        fecha_hora=payload.fecha_hora,
        contaminante=payload.contaminante,
        valor=valor_canonico,
        unidad=umbral.unidad,
        origen_dato="manual",
        registrado_por=current_user.id,
    )
    db.add(medicion)
    await db.commit()
    await db.refresh(medicion)
    return MedicionContaminanteOut.model_validate(medicion)


@router.patch("/contaminantes/{medicion_id}", response_model=MedicionContaminanteOut)
async def corregir_medicion_contaminante(
    medicion_id: int,
    payload: MedicionContaminanteUpdate,
    _: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MedicionContaminanteOut:
    """Corrige una medición de contaminante existente (RF-04.9)."""
    res = await db.execute(
        select(MedicionContaminante).where(MedicionContaminante.id == medicion_id)
    )
    medicion = res.scalar_one_or_none()
    if medicion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medición de contaminante no encontrada.",
        )

    if payload.fecha_hora is not None:
        medicion.fecha_hora = payload.fecha_hora

    if payload.valor is not None or payload.unidad is not None:
        umbral_res = await db.execute(
            select(UmbralConfiguracion).where(
                UmbralConfiguracion.contaminante == medicion.contaminante
            )
        )
        umbral = umbral_res.scalar_one()
        nuevo_valor = payload.valor if payload.valor is not None else medicion.valor
        nueva_unidad = payload.unidad if payload.unidad is not None else medicion.unidad
        try:
            medicion.valor = validar_rango_umbral(
                contaminante=medicion.contaminante,
                valor=nuevo_valor,
                unidad=nueva_unidad,
                umbral=umbral,
            )
            medicion.unidad = umbral.unidad
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

    await db.commit()
    await db.refresh(medicion)
    return MedicionContaminanteOut.model_validate(medicion)


@router.delete("/contaminantes/{medicion_id}", response_model=MessageResponse)
async def eliminar_medicion_contaminante(
    medicion_id: int,
    _: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Elimina un registro erróneo de medición de contaminante."""
    res = await db.execute(
        select(MedicionContaminante).where(MedicionContaminante.id == medicion_id)
    )
    medicion = res.scalar_one_or_none()
    if medicion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medición de contaminante no encontrada.",
        )
    await db.delete(medicion)
    await db.commit()
    return MessageResponse(detail="Medición eliminada correctamente.")


@router.post("/importar", response_model=ImportacionResponse)
async def importar_mediciones(
    file: UploadFile = File(...),
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> ImportacionResponse:
    """Importa mediciones masivas desde CSV o Excel validando fila por fila (RF-04.8)."""
    contenido = await file.read()
    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo enviado está vacío.",
        )
    return await procesar_archivo_mediciones(
        file_bytes=contenido,
        filename=file.filename or "",
        registrado_por=current_user.id,
        db=db,
    )


@router.get("/meteorologia", response_model=list[MedicionMeteorologicaOut])
async def listar_meteorologia(
    estacion_id: Optional[uuid.UUID] = Query(default=None),
    fecha_inicio: Optional[datetime] = Query(default=None),
    fecha_fin: Optional[datetime] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MedicionMeteorologicaOut]:
    """Consulta historial de variables meteorológicas (RF-05.6)."""
    stmt = (
        select(MedicionMeteorologica)
        .order_by(MedicionMeteorologica.fecha_hora.desc())
        .limit(limit)
        .offset(offset)
    )
    if estacion_id is not None:
        stmt = stmt.where(MedicionMeteorologica.estacion_id == estacion_id)
    if fecha_inicio is not None:
        stmt = stmt.where(MedicionMeteorologica.fecha_hora >= fecha_inicio)
    if fecha_fin is not None:
        stmt = stmt.where(MedicionMeteorologica.fecha_hora <= fecha_fin)

    res = await db.execute(stmt)
    return [MedicionMeteorologicaOut.model_validate(m) for m in res.scalars().all()]


@router.post(
    "/meteorologia",
    response_model=MedicionMeteorologicaOut,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_meteorologia(
    payload: MedicionMeteorologicaCreate,
    current_user: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MedicionMeteorologicaOut:
    """Registra temperatura y viento asociados a una estación de monitoreo."""
    await _ensure_estacion_exists(payload.estacion_id, db)

    dup = await db.execute(
        select(MedicionMeteorologica.id).where(
            MedicionMeteorologica.estacion_id == payload.estacion_id,
            MedicionMeteorologica.fecha_hora == payload.fecha_hora,
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un registro meteorológico para esa estación y fecha_hora.",
        )

    cardinal = payload.direccion_cardinal or grados_a_cardinal(
        payload.direccion_viento_grados
    )
    registro = MedicionMeteorologica(
        estacion_id=payload.estacion_id,
        fecha_hora=payload.fecha_hora,
        temperatura_c=payload.temperatura_c,
        velocidad_viento=payload.velocidad_viento,
        unidad_viento=payload.unidad_viento,
        direccion_viento_grados=payload.direccion_viento_grados,
        direccion_cardinal=cardinal,
        registrado_por=current_user.id,
    )
    db.add(registro)
    await db.commit()
    await db.refresh(registro)
    return MedicionMeteorologicaOut.model_validate(registro)


@router.patch("/meteorologia/{medicion_id}", response_model=MedicionMeteorologicaOut)
async def actualizar_meteorologia(
    medicion_id: int,
    payload: MedicionMeteorologicaUpdate,
    _: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MedicionMeteorologicaOut:
    """Actualiza una observación meteorológica existente."""
    res = await db.execute(
        select(MedicionMeteorologica).where(MedicionMeteorologica.id == medicion_id)
    )
    registro = res.scalar_one_or_none()
    if registro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro meteorológico no encontrado.",
        )

    for field in (
        "temperatura_c",
        "velocidad_viento",
        "unidad_viento",
        "direccion_viento_grados",
        "direccion_cardinal",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(registro, field, value)

    if payload.direccion_viento_grados is not None and payload.direccion_cardinal is None:
        registro.direccion_cardinal = grados_a_cardinal(payload.direccion_viento_grados)

    await db.commit()
    await db.refresh(registro)
    return MedicionMeteorologicaOut.model_validate(registro)


@router.delete("/meteorologia/{medicion_id}", response_model=MessageResponse)
async def eliminar_meteorologia(
    medicion_id: int,
    _: Usuario = Depends(require_roles("administrador", "tecnico_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Elimina un registro meteorológico."""
    res = await db.execute(
        select(MedicionMeteorologica).where(MedicionMeteorologica.id == medicion_id)
    )
    registro = res.scalar_one_or_none()
    if registro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro meteorológico no encontrado.",
        )
    await db.delete(registro)
    await db.commit()
    return MessageResponse(detail="Registro meteorológico eliminado correctamente.")
