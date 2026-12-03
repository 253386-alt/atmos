from sqlalchemy import Column, String, Text, Numeric, ForeignKey, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry
from app.core.database import Base
import uuid


class ZonasEstudio(Base):
    __tablename__ = "zonas_estudio"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nombre = Column(String(150), nullable=False)
    descripcion = Column(Text, nullable=True)
    poligono = Column(Geometry("POLYGON", srid=4326), nullable=False)
    area_km2 = Column(Numeric(12, 4), nullable=True)
    elevacion_min_msnm = Column(Numeric(8, 2), nullable=True)
    elevacion_max_msnm = Column(Numeric(8, 2), nullable=True)
    creado_por = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actualizado_en = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)