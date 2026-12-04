"""Punto de entrada principal FastAPI para AtmosMap."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="API geoespacial para monitoreo y modelado 3D de contaminación atmosférica.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Sistema"])
async def root_health() -> dict:
    """Health check básico sin consulta a base de datos."""
    return {"status": "ok", "service": "atmosmap-api", "version": settings.APP_VERSION}
