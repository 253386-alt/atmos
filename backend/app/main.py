"""Punto de entrada principal FastAPI para AtmosMap."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings

logger = logging.getLogger("atmosmap.startup")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Eventos de arranque y apagado de la aplicación."""
    # Arranque: avisar si se usan secretos por defecto de desarrollo
    if settings.is_dev_jwt_secret:
        logger.warning(
            "⚠️  JWT_SECRET usa el valor por defecto de desarrollo o tiene menos de "
            "32 caracteres (longitud detectada: %d). En producción genera uno con: "
            "openssl rand -hex 32 y recrea el contenedor con "
            "`docker compose -f docker-compose.prod.yml up -d --force-recreate`.",
            len(settings.JWT_SECRET),
        )
    if settings.is_dev_database_password:
        logger.warning(
            "⚠️  DATABASE_URL usa la contraseña de desarrollo por defecto. "
            "Cámbiala en .env antes de desplegar a producción."
        )
    yield
    # Apagado: nada especial por ahora


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="API geoespacial para monitoreo y modelado 3D de contaminación atmosférica.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Sistema"])
async def root_health() -> dict:
    """Health check básico sin consulta a base de datos."""
    return {"status": "ok", "service": "atmosmap-api", "version": settings.APP_VERSION}
