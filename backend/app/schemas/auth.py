"""Esquemas Pydantic v2 para autenticación (RF-10.1)."""

from pydantic import BaseModel, EmailStr, Field

from app.schemas.usuario import UsuarioOut


class LoginRequest(BaseModel):
    """Credenciales para inicio de sesión."""

    email: EmailStr
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    """Respuesta con token JWT y perfil del usuario."""

    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


class CambiarPasswordRequest(BaseModel):
    """Solicitud de cambio de contraseña del usuario autenticado."""

    password_actual: str = Field(min_length=1)
    password_nuevo: str = Field(min_length=8, max_length=128)
