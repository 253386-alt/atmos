from sqlalchemy import Column, String, Text, Numeric, ForeignKey, DateTime, func, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geography
from app.core.database import Base
import uuid


class PuntosGeograficos(Base):
    __tablename__ = "puntos_geograficos"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zona_id = Column(UUID(as_uuid=True), ForeignKey("zonas_estudio.id", ondelete="SET NULL"), nullable=True)
    nombre = Column(String(120), nullable=False)
    descripcion = Column(Text, nullable=True)
    latitud = Column(Numeric(10, 7), nullable=False)
    longitud = Column(Numeric(10, 7), nullable=False)
    elevacion_msnm = Column(Numeric(8, 2), nullable=False)
    geom = Column(Geography("POINT", srid=4326), nullable=False)
    origen_dato = Column(String(20), nullable=False, default="manual")
    creado_por = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("latitud BETWEEN -90 AND 90", name="chk_puntos_latitud"),
        CheckConstraint("longitud BETWEEN -180 AND 180", name="chk_puntos_longitud"),
        CheckConstraint("elevacion_msnm BETWEEN -500 AND 9000", name="chk_puntos_elevacion"),
        CheckConstraint("origen_dato IN ('manual', 'csv', 'excel', 'geojson')", name="chk_puntos_origen_dato"),
    )