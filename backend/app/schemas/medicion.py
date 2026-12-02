"""Esquemas Pydantic v2 para mediciones de contaminantes y meteorología (RF-04, RF-05)."""

from datetime import datetime
from decimal import Decimal
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import (
    ContaminanteLiteral,
    UnidadContaminanteLiteral,
    UnidadVientoLiteral,
)


class MedicionContaminanteCreate(BaseModel):
    """Registro manual de una medición de contaminante."""

    estacion_id: uuid.UUID
    fecha_hora: datetime
    contaminante: ContaminanteLiteral
    valor: Decimal = Field(ge=Decimal("0"))
    unidad: UnidadContaminanteLiteral


class MedicionContaminanteUpdate(BaseModel):
    """Corrección de una medición de contaminante existente (RF-04.9)."""

    fecha_hora: Optional[datetime] = None
    valor: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    unidad: Optional[UnidadContaminanteLiteral] = None


class MedicionContaminanteOut(BaseModel):
    """Salida de medición real de estación etiquetada como dato medido."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    estacion_id: uuid.UUID
    fecha_hora: datetime
    contaminante: str
    valor: float
    unidad: str
    origen_dato: str
    tipo_dato: str = "medido"
    creado_en: datetime
    actualizado_en: datetime


class ImportacionErrorItem(BaseModel):
    """Detalle de error puntual por fila durante carga masiva."""

    fila: int
    motivo: str


class ImportacionResponse(BaseModel):
    """Resumen de carga masiva CSV/Excel."""

    insertados: int
    errores: list[ImportacionErrorItem]


class MedicionMeteorologicaCreate(BaseModel):
    """Registro de variables meteorológicas asociadas a una estación (RF-05)."""

    estacion_id: uuid.UUID
    fecha_hora: datetime
    temperatura_c: Optional[Decimal] = Field(
        default=None, ge=Decimal("-60"), le=Decimal("65")
    )
    velocidad_viento: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), le=Decimal("200")
    )
    unidad_viento: UnidadVientoLiteral = "m/s"
    direccion_viento_grados: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), le=Decimal("360")
    )
    direccion_cardinal: Optional[str] = Field(default=None, max_length=5)


class MedicionMeteorologicaUpdate(BaseModel):
    """Actualización parcial de observación meteorológica."""

    temperatura_c: Optional[Decimal] = Field(
        default=None, ge=Decimal("-60"), le=Decimal("65")
    )
    velocidad_viento: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), le=Decimal("200")
    )
    unidad_viento: Optional[UnidadVientoLiteral] = None
    direccion_viento_grados: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), le=Decimal("360")
    )
    direccion_cardinal: Optional[str] = Field(default=None, max_length=5)


class MedicionMeteorologicaOut(BaseModel):
    """Salida de observación meteorológica."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    estacion_id: uuid.UUID
    fecha_hora: datetime
    temperatura_c: Optional[float] = None
    velocidad_viento: Optional[float] = None
    unidad_viento: str
    direccion_viento_grados: Optional[float] = None
    direccion_cardinal: Optional[str] = None
    creado_en: datetime
    actualizado_en: datetime
