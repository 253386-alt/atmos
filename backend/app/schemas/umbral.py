"""Esquemas Pydantic v2 para umbrales configurables de contaminación."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class UmbralOut(BaseModel):
    """Configuración de rangos válidos y niveles de alerta por contaminante."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    contaminante: str
    unidad: str
    rango_min_valido: float
    rango_max_valido: float
    nivel_moderado: float
    nivel_alto: float
    nivel_critico: float
    actualizado_en: datetime


class UmbralUpdate(BaseModel):
    """Actualización parcial de umbrales y rangos configurables (solo administrador)."""

    rango_min_valido: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    rango_max_valido: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    nivel_moderado: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    nivel_alto: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    nivel_critico: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
