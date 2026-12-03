from fastapi import APIRouter

api_router = APIRouter()

# Routers de Ryoko (Módulo A) — se importan una vez existan en feat/ryoko-modulo-a
# from app.api.v1.endpoints import auth, usuarios, estaciones, mediciones, umbrales
# api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
# api_router.include_router(usuarios.router, prefix="/usuarios", tags=["usuarios"])
# api_router.include_router(estaciones.router, prefix="/estaciones", tags=["estaciones"])
# api_router.include_router(mediciones.router, prefix="/mediciones", tags=["mediciones"])
# api_router.include_router(umbrales.router, prefix="/umbrales", tags=["umbrales"])

# Routers de Nafate (Módulo B) — se importan una vez existan en feat/nafate-esqueleto-backend
# from app.api.v1.endpoints import geografia, dem, interpolacion, analitica
# api_router.include_router(geografia.router, prefix="/zonas", tags=["zonas"])
# api_router.include_router(geografia.router, prefix="/puntos-geograficos", tags=["puntos-geograficos"])
# api_router.include_router(dem.router, prefix="/dem", tags=["dem"])
# api_router.include_router(interpolacion.router, prefix="/mapas", tags=["mapas"])
# api_router.include_router(analitica.router, prefix="/analitica", tags=["analitica"])

@api_router.get("/health", tags=["health"])
async def router_health():
    return {"status": "ok"}