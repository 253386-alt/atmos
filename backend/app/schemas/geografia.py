from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class ZonaBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=150)
    descripcion: Optional[str] = None


class ZonaCreate(ZonaBase):
    poligono_geojson: Dict[str, Any]


class ZonaUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=1, max_length=150)
    descripcion: Optional[str] = None
    poligono_geojson: Optional[Dict[str, Any]] = None


class ZonaOut(ZonaBase):
    id: UUID
    poligono_geojson: Optional[Dict[str, Any]] = None
    area_km2: Optional[float] = None
    elevacion_min_msnm: Optional[float] = None
    elevacion_max_msnm: Optional[float] = None
    creado_por: Optional[UUID] = None
    creado_en: datetime
    actualizado_en: datetime

    model_config = {"from_attributes": True}


class PuntoGeograficoBase(BaseModel):
    zona_id: Optional[UUID] = None
    nombre: str = Field(..., min_length=1, max_length=120)
    descripcion: Optional[str] = None
    latitud: float
    longitud: float
    elevacion_msnm: float
    origen_dato: str = "manual"

    @field_validator("latitud")
    @classmethod
    def validar_latitud(cls, v: float) -> float:
        if not -90 <= v <= 90:
            raise ValueError("La latitud debe estar entre -90 y 90")
        return v

    @field_validator("longitud")
    @classmethod
    def validar_longitud(cls, v: float) -> float:
        if not -180 <= v <= 180:
            raise ValueError("La longitud debe estar entre -180 y 180")
        return v

    @field_validator("elevacion_msnm")
    @classmethod
    def validar_elevacion(cls, v: float) -> float:
        if not -500 <= v <= 9000:
            raise ValueError("La elevación debe estar entre -500 y 9000 m.s.n.m.")
        return v

    @field_validator("origen_dato")
    @classmethod
    def validar_origen_dato(cls, v: str) -> str:
        if v not in ("manual", "csv", "excel", "geojson"):
            raise ValueError("origen_dato debe ser: manual, csv, excel o geojson")
        return v


class PuntoGeograficoCreate(PuntoGeograficoBase):
    pass


class PuntoGeograficoUpdate(BaseModel):
    zona_id: Optional[UUID] = None
    nombre: Optional[str] = Field(None, min_length=1, max_length=120)
    descripcion: Optional[str] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    elevacion_msnm: Optional[float] = None
    origen_dato: Optional[str] = None


class PuntoGeograficoOut(PuntoGeograficoBase):
    id: UUID
    creado_por: Optional[UUID] = None
    creado_en: datetime

    model_config = {"from_attributes": True}