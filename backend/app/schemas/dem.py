from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class DEMBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=150)
    zona_id: Optional[UUID] = None
    formato: str = "GeoTIFF"
    resolucion_metros: Optional[float] = None
    elevacion_min_msnm: Optional[float] = None
    elevacion_max_msnm: Optional[float] = None
    bounds: List[float] = Field(..., min_length=4, max_length=4)


class DEMCreate(DEMBase):
    pass


class DEMOut(DEMBase):
    id: UUID
    ruta_archivo: str
    ruta_heightmap_png: str
    ruta_textura_png: Optional[str] = None
    bbox_oeste: float
    bbox_sur: float
    bbox_este: float
    bbox_norte: float
    subido_por: Optional[UUID] = None
    creado_en: datetime
    heightmap_url: Optional[str] = None
    texture_url: Optional[str] = None
    elevation_decoder: Dict[str, Any] = {
        "rScaler": 256,
        "gScaler": 1,
        "bScaler": 0.00390625,
        "offset": -32768,
    }

    model_config = {"from_attributes": True}