"""Pruebas de la detección de secretos por defecto en la configuración."""

from app.core.config import Settings


def test_jwt_secret_por_defecto_se_detecta_como_inseguro() -> None:
    """El valor de desarrollo y los secretos cortos deben marcarse inseguros."""
    por_defecto = "cambia_este_secreto_en_produccion_por_64_chars_hex"
    assert Settings(JWT_SECRET=por_defecto).is_dev_jwt_secret is True
    assert Settings(JWT_SECRET="corta").is_dev_jwt_secret is True


def test_jwt_secret_hex_de_64_caracteres_se_acepta() -> None:
    """Un secreto de 64 caracteres generado con `openssl rand -hex 32` es válido."""
    secreto = "0123456789abcdef" * 4
    configuracion = Settings(JWT_SECRET=secreto)
    assert len(secreto) == 64
    assert configuracion.is_dev_jwt_secret is False


def test_password_de_base_de_datos_por_defecto_se_detecta() -> None:
    """La contraseña de desarrollo de PostgreSQL debe marcarse como insegura."""
    configuracion = Settings(
        DATABASE_URL="postgresql+asyncpg://atmosmap_user:atmosmap_dev_2026@db:5432/atmosmap"
    )
    assert configuracion.is_dev_database_password is True

    configuracion_rds = Settings(
        DATABASE_URL=(
            "postgresql+asyncpg://postgres:secreta@"
            "atmosmap-db.xxxx.us-east-1.rds.amazonaws.com:5432/atmosmap?ssl=require"
        )
    )
    assert configuracion_rds.is_dev_database_password is False
