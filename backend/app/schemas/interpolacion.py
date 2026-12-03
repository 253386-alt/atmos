from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class InterpolacionRequest(BaseModel):
    contaminante: str = Field(..., description="PM2.5, PM10, NO2, SO2, CO u O3")
    fecha_hora: datetime
    tolerancia_minutos: int = Field(default=30, ge=0)
    metodo: str = Field(default="kriging", description="idw o kriging")
    modelo_variograma: Optional[str] = Field(default="spherical", description="spherical, exponential, gaussian")
    potencia_idw: float = Field(default=2.0, gt=0, description="Potencia para IDW")
    resolucion_malla: int = Field(default=40, ge=10, le=200, description="Celdas por lado de la rejilla")
    zona_id: Optional[UUID] = None

    @field_validator("contaminante")
    @classmethod
    def validar_contaminante(cls, v: str) -> str:
        validos = ("PM2.5", "PM10", "NO2", "SO2", "CO", "O3")
        if v not in validos:
            raise ValueError(f"Contaminante inválido. Debe ser uno de: {', '.join(validos)}")
        return v

    @field_validator("metodo")
    @classmethod
    def validar_metodo(cls, v: str) -> str:
        if v not in ("idw", "kriging"):
            raise ValueError("El método debe ser 'idw' o 'kriging'")
        return v


class NivelUmbrales(BaseModel):
    nivel_moderado: float
    nivel_alto: float
    nivel_critico: float


class MedicionReal(BaseModel):
    tipo_dato: str = "medido"
    estacion_id: UUID
    codigo: str
    nombre: str
    longitud: float
    latitud: float
    elevacion_msnm: float
    valor: float
    nivel_alerta: str
    color_hex: str


class SuperficieInterpolada(BaseModel):
    tipo_dato: str = "estimado"
    longitud: float
    latitud: float
    elevacion_msnm: float
    valor: float
    varianza: Optional[float] = None
    nivel_alerta: str
    color_hex: str


class InterpolacionResponse(BaseModel):
    contaminante: str
    unidad: str
    metodo: str
    fecha_hora: datetime
    bbox: List[float]
    cell_size_deg: float
    umbrales: NivelUmbrales
    mediciones_reales: List[MedicionReal]
    superficie_interpolada: List[SuperficieInterpolada]

    model_config = {"from_attributes": True}