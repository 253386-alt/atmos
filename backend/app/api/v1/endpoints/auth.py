"""Endpoints de autenticación, perfil y cambio de contraseña (RF-10.1)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.usuario import Usuario
from app.schemas.auth import CambiarPasswordRequest, LoginRequest, LoginResponse
from app.schemas.common import MessageResponse
from app.schemas.usuario import UsuarioOut

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> LoginResponse:
    """Autentica al usuario con correo y contraseña y devuelve un JWT."""
    result = await db.execute(
        select(Usuario).where(Usuario.email == payload.email.lower().strip())
    )
    usuario = result.scalar_one_or_none()

    if usuario is None or not verify_password(payload.password, usuario.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo electrónico o contraseña incorrectos.",
        )

    if not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta de usuario está desactivada. Contacte al administrador.",
        )

    token = create_access_token(usuario.id, usuario.rol.nombre)
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        usuario=UsuarioOut.from_orm_user(usuario),
    )


@router.get("/me", response_model=UsuarioOut)
async def get_me(current_user: Usuario = Depends(get_current_user)) -> UsuarioOut:
    """Devuelve el perfil del usuario autenticado actualmente."""
    return UsuarioOut.from_orm_user(current_user)


@router.post("/logout", response_model=MessageResponse)
async def logout(_: Usuario = Depends(get_current_user)) -> MessageResponse:
    """Cierra la sesión del usuario (el cliente debe descartar el token JWT)."""
    return MessageResponse(detail="Sesión cerrada correctamente.")


@router.patch("/cambiar-password", response_model=MessageResponse)
async def cambiar_password(
    payload: CambiarPasswordRequest,
    current_user: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Permite al usuario autenticado actualizar su propia contraseña."""
    if not verify_password(payload.password_actual, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual no es correcta.",
        )

    current_user.password_hash = hash_password(payload.password_nuevo)
    await db.commit()
    return MessageResponse(detail="Contraseña actualizada correctamente.")
