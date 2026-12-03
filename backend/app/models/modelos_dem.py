from sqlalchemy import Column, String, Text, Numeric, ForeignKey, DateTime, func, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry
from app.core.database import Base
import uuid


class ModelosDEM(Base):
    __tablename__ = "modelos_dem"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zona_id = Column(UUID(as_uuid=True), ForeignKey("zonas_estudio.id", ondelete="SET NULL"), nullable=True)
    nombre = Column(String(150), nullable=False)
    ruta_archivo = Column(Text, nullable=False)
    ruta_heightmap_png = Column(Text, nullable=False)
    ruta_textura_png = Column(Text, nullable=True)
    formato = Column(String(20), nullable=False, default="GeoTIFF")
    resolucion_metros = Column(Numeric(8, 2), nullable=True)
    elevacion_min_msnm = Column(Numeric(8, 2), nullable=True)
    elevacion_max_msnm = Column(Numeric(8, 2), nullable=True)
    bbox_oeste = Column(Numeric(10, 7), nullable=False)
    bbox_sur = Column(Numeric(10, 7), nullable=False)
    bbox_este = Column(Numeric(10, 7), nullable=False)
    bbox_norte = Column(Numeric(10, 7), nullable=False)
    bbox = Column(Geometry("POLYGON", srid=4326), nullable=True)
    subido_por = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("formato IN ('GeoTIFF', 'ASCII_GRID')", name="chk_dem_formato"),
        CheckConstraint("bbox_oeste BETWEEN -180 AND 180", name="chk_dem_bbox_oeste"),
        CheckConstraint("bbox_sur BETWEEN -90 AND 90", name="chk_dem_bbox_sur"),
        CheckConstraint("bbox_este BETWEEN -180 AND 180", name="chk_dem_bbox_este"),
        CheckConstraint("bbox_norte BETWEEN -90 AND 90", name="chk_dem_bbox_norte"),
    )