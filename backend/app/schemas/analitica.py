from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class EstadisticasConcentracion(BaseModel):
    minimo: float
    maximo: float
    promedio: float
    desviacion_estandar: float
    total_mediciones: int


class RankingEstacion(BaseModel):
    estacion_id: UUID
    codigo: str
    nombre: str
    promedio: float
    maximo: float
    nivel_alerta: str


class PuntoCritico(BaseModel):
    tipo_dato: str = "medido"
    longitud: float
    latitud: float
    valor: float
    nivel_alerta: str
    referencia: Optional[str] = None


class ZonasCriticasResponse(BaseModel):
    contaminante: str
    unidad: str
    estadisticas: EstadisticasConcentracion
    ranking_estaciones: List[RankingEstacion]
    puntos_criticos: List[PuntoCritico]

    model_config = {"from_attributes": True}


class SerieTemporal(BaseModel):
    periodo: str  # ISO 8601
    promedio: float
    minimo: float
    maximo: float
    cantidad: int


class CompararResponse(BaseModel):
    contaminante: str
    unidad: str
    granularidad: str
    series: List[SerieTemporal]
    variacion_porcentual: float

    model_config = {"from_attributes": True}


class RegistroCorrelacionMeteo(BaseModel):
    fecha_hora: datetime
    estacion_nombre: str
    valor_contaminante: float
    unidad: str
    temperatura_c: Optional[float] = None
    velocidad_viento: Optional[float] = None
    unidad_viento: Optional[str] = None
    direccion_viento_grados: Optional[float] = None
    direccion_cardinal: Optional[str] = None

    model_config = {"from_attributes": True}