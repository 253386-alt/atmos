from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.router import api_router

app = FastAPI(
    title="AtmosMap API",
    description="Backend geoespacial de monitoreo de contaminación atmosférica",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "service": "atmosmap-api"}


@app.get("/api/v1/health", tags=["health"])
async def health_v1():
    return {"status": "ok", "service": "atmosmap-api", "version": "1.0.0"}