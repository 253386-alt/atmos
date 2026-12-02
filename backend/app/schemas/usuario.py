"""Esquemas Pydantic v2 para gestión de usuarios y roles (RF-10.2, RF-10.3)."""

from datetime import datetime
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import RolLiteral


class UsuarioOut(BaseModel):
    """Representación pública de un usuario con su rol."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre_completo: str
    email: EmailStr
    rol: str
    activo: bool
    creado_en: Optional[datetime] = None

    @classmethod
    def from_orm_user(cls, usuario) -> "UsuarioOut":
        """Construye UsuarioOut extrayendo el nombre del rol relacionado."""
        return cls(
            id=usuario.id,
            nombre_completo=usuario.nombre_completo,
            email=usuario.email,
            rol=usuario.rol.nombre,
            activo=usuario.activo,
            creado_en=usuario.creado_en,
        )


class UsuarioCreate(BaseModel):
    """Payload para crear un usuario (solo administrador)."""

    nombre_completo: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    rol: RolLiteral


class UsuarioUpdate(BaseModel):
    """Payload parcial para actualizar datos, rol, estado o contraseña de un usuario."""

    nombre_completo: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    rol: Optional[RolLiteral] = None
    activo: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
