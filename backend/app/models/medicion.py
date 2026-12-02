"""Modelos ORM para mediciones de contaminantes y variables meteorológicas (RF-04, RF-05)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Numeric, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class MedicionContaminante(Base):
    """Concentraciones de contaminantes atmosféricos con precisión NUMERIC(12, 6)."""

    __tablename__ = "mediciones_contaminantes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    estacion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("estaciones.id", ondelete="CASCADE"), nullable=False
    )
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    contaminante: Mapped[str] = mapped_column(String(20), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    unidad: Mapped[str] = mapped_column(String(15), nullable=False)
    origen_dato: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'manual'")
    )
    registrado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MedicionMeteorologica(Base):
    """Observaciones meteorológicas por estación con precisión NUMERIC(12, 6)."""

    __tablename__ = "mediciones_meteorologicas"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    estacion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("estaciones.id", ondelete="CASCADE"), nullable=False
    )
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    temperatura_c: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 6), nullable=True
    )
    velocidad_viento: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 6), nullable=True
    )
    unidad_viento: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=text("'m/s'")
    )
    direccion_viento_grados: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 6), nullable=True
    )
    direccion_cardinal: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    registrado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
