"""Esquemas compartidos de respuesta y constantes de validación."""

from typing import Literal
from pydantic import BaseModel

RolLiteral = Literal[
    "administrador",
    "tecnico_ambiental",
    "analista_ambiental",
    "usuario_consulta",
]

ContaminanteLiteral = Literal["PM2.5", "PM10", "NO2", "SO2", "CO", "O3"]
UnidadContaminanteLiteral = Literal["ug/m3", "ppm"]
UnidadVientoLiteral = Literal["m/s", "km/h"]


class MessageResponse(BaseModel):
    """Respuesta estándar para mensajes informativos."""

    detail: str
