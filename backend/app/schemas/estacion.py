"""Esquemas Pydantic v2 para estaciones de monitoreo e historial (RF-03)."""

from datetime import datetime
from decimal import Decimal
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class EstacionCreate(BaseModel):
    """Payload para registrar una nueva estación de monitoreo."""

    codigo: str = Field(min_length=2, max_length=30)
    nombre: str = Field(min_length=2, max_length=150)
    descripcion: Optional[str] = None
    ubicacion_texto: Optional[str] = Field(default=None, max_length=255)
    latitud: Decimal = Field(ge=Decimal("-90"), le=Decimal("90"))
    longitud: Decimal = Field(ge=Decimal("-180"), le=Decimal("180"))
    elevacion_msnm: Decimal = Field(ge=Decimal("-500"), le=Decimal("9000"))
    zona_id: Optional[uuid.UUID] = None


class EstacionUpdate(BaseModel):
    """Payload para actualizar los datos de una estación existente."""

    codigo: Optional[str] = Field(default=None, min_length=2, max_length=30)
    nombre: Optional[str] = Field(default=None, min_length=2, max_length=150)
    descripcion: Optional[str] = None
    ubicacion_texto: Optional[str] = Field(default=None, max_length=255)
    latitud: Optional[Decimal] = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitud: Optional[Decimal] = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    elevacion_msnm: Optional[Decimal] = Field(
        default=None, ge=Decimal("-500"), le=Decimal("9000")
    )
    zona_id: Optional[uuid.UUID] = None


class EstacionEstadoUpdate(BaseModel):
    """Payload para activar o desactivar una estación sin borrar su historial."""

    activa: bool
    detalle: Optional[str] = None


class EstacionOut(BaseModel):
    """Representación de salida de una estación de monitoreo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nombre: str
    descripcion: Optional[str] = None
    ubicacion_texto: Optional[str] = None
    latitud: float
    longitud: float
    elevacion_msnm: float
    zona_id: Optional[uuid.UUID] = None
    activa: bool
    creado_en: datetime
    actualizado_en: datetime


class HistorialEstacionOut(BaseModel):
    """Entrada de auditoría en el historial de una estación."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    estacion_id: uuid.UUID
    accion: str
    detalle: Optional[str] = None
    usuario_id: Optional[uuid.UUID] = None
    fecha_hora: datetime


class EstacionHistorialResponse(BaseModel):
    """Respuesta consolidada de historial de estación (bitácora + últimas lecturas)."""

    estacion: EstacionOut
    eventos: list[HistorialEstacionOut]
    ultimas_contaminantes: list[dict]
    ultimas_meteorologia: list[dict]
