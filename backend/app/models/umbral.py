"""Modelo ORM para umbrales configurables de contaminación (RF-04.10, RF-07.2)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UmbralConfiguracion(Base):
    """Rangos válidos de ingesta y niveles de alerta por contaminante."""

    __tablename__ = "umbrales_configuracion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contaminante: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    unidad: Mapped[str] = mapped_column(String(15), nullable=False)
    rango_min_valido: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default=text("0")
    )
    rango_max_valido: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    nivel_moderado: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    nivel_alto: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    nivel_critico: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    actualizado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
