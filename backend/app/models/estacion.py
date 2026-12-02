"""Modelos ORM para estaciones de monitoreo e historial de eventos (RF-03)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    FetchedValue,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Estacion(Base):
    """Estaciones físicas de monitoreo ambiental con geometría PointZ (SRID 4326)."""

    __tablename__ = "estaciones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    codigo: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ubicacion_texto: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latitud: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    longitud: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    elevacion_msnm: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    geom: Mapped[object] = mapped_column(
        Geography(geometry_type="POINTZ", srid=4326),
        nullable=False,
        server_default=FetchedValue(),
        server_onupdate=FetchedValue(),
    )
    zona_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("zonas_estudio.id", ondelete="SET NULL"), nullable=True
    )
    activa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("TRUE")
    )
    creado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    historial: Mapped[list["HistorialEstacion"]] = relationship(
        "HistorialEstacion",
        back_populates="estacion",
        cascade="all, delete-orphan",
        order_by="HistorialEstacion.fecha_hora.desc()",
    )


class HistorialEstacion(Base):
    """Bitácora de auditoría de cambios y activación/desactivación de estaciones."""

    __tablename__ = "historial_estaciones"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    estacion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("estaciones.id", ondelete="CASCADE"), nullable=False
    )
    accion: Mapped[str] = mapped_column(String(30), nullable=False)
    detalle: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    usuario_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    estacion: Mapped[Estacion] = relationship("Estacion", back_populates="historial")
