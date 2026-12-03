"""Modelos ORM geoespaciales: zonas de estudio, puntos, modelos DEM y auditoría de reportes."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from geoalchemy2 import Geography, Geometry
from sqlalchemy import DateTime, FetchedValue, ForeignKey, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ZonaEstudio(Base):
    """Polígonos geográficos que delimitan áreas de estudio (RF-01.5)."""

    __tablename__ = "zonas_estudio"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    poligono: Mapped[object] = mapped_column(
        Geometry(geometry_type="POLYGON", srid=4326), nullable=False
    )
    area_km2: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 4), server_default=FetchedValue(), server_onupdate=FetchedValue()
    )
    elevacion_min_msnm: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    elevacion_max_msnm: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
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


class PuntoGeografico(Base):
    """Puntos de referencia topográfica independientes de las estaciones (RF-01.1 - RF-01.4)."""

    __tablename__ = "puntos_geograficos"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    zona_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("zonas_estudio.id", ondelete="SET NULL"), nullable=True
    )
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latitud: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    longitud: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    elevacion_msnm: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    geom: Mapped[object] = mapped_column(
        Geography(geometry_type="POINTZ", srid=4326),
        nullable=False,
        server_default=FetchedValue(),
        server_onupdate=FetchedValue(),
    )
    origen_dato: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'manual'")
    )
    creado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModeloDEM(Base):
    """Metadatos y rutas PNG Terrarium de Modelos Digitales de Elevación (RF-02)."""

    __tablename__ = "modelos_dem"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    zona_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("zonas_estudio.id", ondelete="SET NULL"), nullable=True
    )
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    ruta_archivo: Mapped[str] = mapped_column(Text, nullable=False)
    ruta_heightmap_png: Mapped[str] = mapped_column(Text, nullable=False)
    ruta_textura_png: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    formato: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'GeoTIFF'")
    )
    resolucion_metros: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    elevacion_min_msnm: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    elevacion_max_msnm: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2), nullable=True
    )
    bbox_oeste: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    bbox_sur: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    bbox_este: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    bbox_norte: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    bbox: Mapped[Optional[object]] = mapped_column(
        Geometry(geometry_type="POLYGON", srid=4326), nullable=True
    )
    subido_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ReporteGenerado(Base):
    """Bitácora de reportes PDF exportados (RF-07.7, RF-09)."""

    __tablename__ = "reportes_generados"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    tipo_reporte: Mapped[str] = mapped_column(String(40), nullable=False)
    contaminante: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    estacion_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("estaciones.id", ondelete="SET NULL"), nullable=True
    )
    parametros_filtro: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    generado_por: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
