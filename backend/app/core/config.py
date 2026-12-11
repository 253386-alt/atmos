"""Configuración central de AtmosMap mediante variables de entorno."""

from functools import lru_cache
from typing import Union

from pydantic_settings import BaseSettings, SettingsConfigDict


# Valores por defecto de desarrollo (detectados para avisar en arranque)
_DEV_DB_PASSWORD = "atmosmap_dev_2026"
_DEV_JWT_SECRET = "cambia_este_secreto_en_produccion_por_64_chars_hex"


class Settings(BaseSettings):
    """Parámetros de entorno de la aplicación."""

    APP_NAME: str = "AtmosMap API"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        f"postgresql+asyncpg://atmosmap_user:{_DEV_DB_PASSWORD}@localhost:5432/atmosmap"
    )

    JWT_SECRET: str = _DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: Union[str, list[str]] = (
        "http://localhost:5173,http://127.0.0.1:5173"
    )
    # Expresión regular opcional para orígenes dinámicos (previews de Vercel).
    # Ejemplo: ^https://mi-proyecto-[a-z0-9-]+\.vercel\.app$
    CORS_ORIGIN_REGEX: str = ""
    UPLOAD_DIR: str = "/app/uploads"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Devuelve la lista limpia de orígenes CORS permitidos."""
        if isinstance(self.CORS_ORIGINS, str):
            return [
                origin.strip()
                for origin in self.CORS_ORIGINS.split(",")
                if origin.strip()
            ]
        return list(self.CORS_ORIGINS)

    @property
    def cors_origin_regex(self) -> str | None:
        """Devuelve la regex de orígenes CORS o None si no está configurada."""
        valor = self.CORS_ORIGIN_REGEX.strip()
        return valor or None

    @property
    def is_dev_database_password(self) -> bool:
        """True si DATABASE_URL usa la contraseña de desarrollo por defecto."""
        return _DEV_DB_PASSWORD in self.DATABASE_URL

    @property
    def is_dev_jwt_secret(self) -> bool:
        """True si JWT_SECRET es el valor de desarrollo por defecto o muy corto."""
        return self.JWT_SECRET == _DEV_JWT_SECRET or len(self.JWT_SECRET) < 32


@lru_cache
def get_settings() -> Settings:
    """Retorna una instancia cacheada de Settings."""
    return Settings()


settings = get_settings()
