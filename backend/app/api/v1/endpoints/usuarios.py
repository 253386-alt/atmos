"""Endpoints CRUD de gestión de usuarios y asignación de roles (RF-10.2, RF-10.3)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import hash_password, require_roles
from app.models.usuario import Rol, Usuario
from app.schemas.common import MessageResponse
from app.schemas.usuario import UsuarioCreate, UsuarioOut, UsuarioUpdate

router = APIRouter(prefix="/usuarios", tags=["Usuarios"])


async def _contar_admins_activos(
    db: AsyncSession, excluir_id: uuid.UUID | None = None
) -> int:
    """Cuenta los usuarios activos con rol administrador, opcionalmente excluyendo uno."""
    stmt = (
        select(func.count())
        .select_from(Usuario)
        .join(Rol, Usuario.rol_id == Rol.id)
        .where(Rol.nombre == "administrador", Usuario.activo.is_(True))
    )
    if excluir_id is not None:
        stmt = stmt.where(Usuario.id != excluir_id)
    return int((await db.execute(stmt)).scalar_one())


async def _nombre_rol(db: AsyncSession, rol_id: int) -> str:
    """Obtiene el nombre del rol a partir de su identificador."""
    res = await db.execute(select(Rol.nombre).where(Rol.id == rol_id))
    return str(res.scalar_one())


@router.get("", response_model=list[UsuarioOut])
async def listar_usuarios(
    _: Usuario = Depends(require_roles("administrador")),
    db: AsyncSession = Depends(get_db),
) -> list[UsuarioOut]:
    """Lista todos los usuarios registrados (solo administrador)."""
    result = await db.execute(select(Usuario).order_by(Usuario.creado_en.desc()))
    usuarios = result.scalars().all()
    return [UsuarioOut.from_orm_user(u) for u in usuarios]


@router.post("", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
async def crear_usuario(
    payload: UsuarioCreate,
    _: Usuario = Depends(require_roles("administrador")),
    db: AsyncSession = Depends(get_db),
) -> UsuarioOut:
    """Crea un nuevo usuario y le asigna un rol RBAC (solo administrador)."""
    email_norm = payload.email.lower().strip()
    existing = await db.execute(select(Usuario).where(Usuario.email == email_norm))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya existe un usuario registrado con el correo '{email_norm}'.",
        )

    rol_res = await db.execute(select(Rol).where(Rol.nombre == payload.rol))
    rol_obj = rol_res.scalar_one_or_none()
    if rol_obj is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El rol '{payload.rol}' no existe en la base de datos.",
        )

    nuevo_usuario = Usuario(
        nombre_completo=payload.nombre_completo.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        rol_id=rol_obj.id,
        activo=True,
    )
    db.add(nuevo_usuario)
    await db.commit()
    await db.refresh(nuevo_usuario)
    return UsuarioOut.from_orm_user(nuevo_usuario)


@router.patch("/{usuario_id}", response_model=UsuarioOut)
async def actualizar_usuario(
    usuario_id: uuid.UUID,
    payload: UsuarioUpdate,
    _: Usuario = Depends(require_roles("administrador")),
    db: AsyncSession = Depends(get_db),
) -> UsuarioOut:
    """Actualiza nombre, correo, rol, estado activo o contraseña de un usuario."""
    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    usuario = result.scalar_one_or_none()
    if usuario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    rol_actual = await _nombre_rol(db, usuario.rol_id)
    nuevo_activo = usuario.activo if payload.activo is None else payload.activo
    nuevo_rol = rol_actual if payload.rol is None else payload.rol

    if rol_actual == "administrador" and usuario.activo:
        deja_de_ser_admin_activo = (not nuevo_activo) or (nuevo_rol != "administrador")
        if deja_de_ser_admin_activo:
            otros_admins = await _contar_admins_activos(db, excluir_id=usuario.id)
            if otros_admins == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "No se puede desactivar ni cambiar de rol al último "
                        "administrador activo."
                    ),
                )

    if payload.email is not None:
        email_norm = payload.email.lower().strip()
        dup = await db.execute(
            select(Usuario).where(Usuario.email == email_norm, Usuario.id != usuario_id)
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El correo '{email_norm}' ya está en uso por otro usuario.",
            )
        usuario.email = email_norm

    if payload.nombre_completo is not None:
        usuario.nombre_completo = payload.nombre_completo.strip()

    if payload.rol is not None:
        rol_res = await db.execute(select(Rol).where(Rol.nombre == payload.rol))
        rol_obj = rol_res.scalar_one_or_none()
        if rol_obj is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El rol '{payload.rol}' no es válido.",
            )
        usuario.rol_id = rol_obj.id

    if payload.activo is not None:
        usuario.activo = payload.activo

    if payload.password is not None:
        usuario.password_hash = hash_password(payload.password)

    await db.commit()
    await db.refresh(usuario)
    return UsuarioOut.from_orm_user(usuario)


@router.delete("/{usuario_id}", response_model=MessageResponse)
async def desactivar_usuario(
    usuario_id: uuid.UUID,
    current_user: Usuario = Depends(require_roles("administrador")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Desactiva un usuario sin eliminar su historial de auditoría."""
    if usuario_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes desactivar tu propia cuenta mientras tienes sesión activa.",
        )

    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id))
    usuario = result.scalar_one_or_none()
    if usuario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    if usuario.activo and await _nombre_rol(db, usuario.rol_id) == "administrador":
        otros_admins = await _contar_admins_activos(db, excluir_id=usuario.id)
        if otros_admins == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se puede desactivar al último administrador activo.",
            )

    usuario.activo = False
    await db.commit()
    return MessageResponse(detail="Usuario desactivado correctamente.")
