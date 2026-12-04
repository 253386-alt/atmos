"""Configuración central de AtmosMap mediante variables de entorno."""

from functools import lru_cache
from typing import Union

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de entorno de la aplicación."""

    APP_NAME: str = "AtmosMap API"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+asyncpg://atmosmap_user:atmosmap_dev_2026@localhost:5432/atmosmap"
    )

    JWT_SECRET: str = "cambia_este_secreto_en_produccion_por_64_chars_hex"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: Union[str, list[str]] = (
        "http://localhost:5173,http://127.0.0.1:5173"
    )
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


@lru_cache
def get_settings() -> Settings:
    """Retorna una instancia cacheada de Settings."""
    return Settings()


settings = get_settings()
