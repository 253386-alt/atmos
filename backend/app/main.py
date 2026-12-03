"""Punto de entrada principal FastAPI para AtmosMap."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.router import api_router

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

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "service": "atmosmap-api"}


@app.get("/api/v1/health", tags=["health"])
async def health_v1():
    return {"status": "ok", "service": "atmosmap-api", "version": "1.0.0"}
