"""Pruebas de integración HTTP del Módulo B (Geografía, DEM 3D, Interpolación IDW/Kriging y Analítica)."""

import io
import uuid

import httpx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_bounds

from app.main import app


def _crear_geotiff_sintetico() -> bytes:
    """Genera un GeoTIFF pequeño en EPSG:4326 en memoria para probar /dem/subir."""
    data = np.linspace(2200.0, 2800.0, 16 * 16, dtype=np.float32).reshape((16, 16))
    transform = from_bounds(-99.20, 19.35, -99.10, 19.45, 16, 16)
    buf = io.BytesIO()
    with rasterio.open(
        buf,
        "w",
        driver="GTiff",
        height=16,
        width=16,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
    ) as dst:
        dst.write(data, 1)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_flujo_completo_modulo_b() -> None:
    """Valida zonas, puntos geográficos, DEM Terrarium PNG, IDW/Kriging y analítica."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Sin token devuelve 401
        no_auth = await client.get("/api/v1/zonas")
        assert no_auth.status_code == 401

        # 2. Login admin
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@atmosmap.org", "password": "AdminAtmos2026!"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 3. CRUD Zona de estudio
        zona_resp = await client.post(
            "/api/v1/zonas",
            headers=headers,
            json={
                "nombre": "Zona Prueba Integración",
                "descripcion": "Polígono de prueba",
                "poligono_geojson": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [-99.20, 19.35],
                            [-99.10, 19.35],
                            [-99.10, 19.45],
                            [-99.20, 19.45],
                            [-99.20, 19.35],
                        ]
                    ],
                },
            },
        )
        assert zona_resp.status_code == 201
        zona_id = zona_resp.json()["id"]
        assert zona_resp.json()["area_km2"] > 0

        # 4. Punto geográfico
        punto_resp = await client.post(
            "/api/v1/puntos-geograficos",
            headers=headers,
            json={
                "zona_id": zona_id,
                "nombre": "Cumbre Test",
                "latitud": 19.40,
                "longitud": -99.15,
                "elevacion_msnm": 2500.0,
            },
        )
        assert punto_resp.status_code == 201
        punto_id = punto_resp.json()["id"]

        # 5. Subir DEM y descargar heightmap.png + texture.png
        tif_bytes = _crear_geotiff_sintetico()
        dem_resp = await client.post(
            "/api/v1/dem/subir",
            headers=headers,
            data={"nombre": "DEM Prueba", "zona_id": zona_id},
            files={"file": ("dem_test.tif", tif_bytes, "image/tiff")},
        )
        assert dem_resp.status_code == 201
        dem_data = dem_resp.json()
        dem_id = dem_data["id"]
        w, s, e, n = dem_data["bounds"]
        assert w < e and s < n

        hm_resp = await client.get(dem_data["heightmap_url"])
        assert hm_resp.status_code == 200
        assert hm_resp.headers["content-type"] == "image/png"

        tx_resp = await client.get(dem_data["texture_url"])
        assert tx_resp.status_code == 200
        assert tx_resp.headers["content-type"] == "image/png"

        # 6. Crear 3 estaciones con lecturas para interpolar
        estaciones_creadas = []
        coords_est = [
            (-99.18, 19.37, 2250.0, 18.5),
            (-99.12, 19.38, 2310.0, 42.0),
            (-99.15, 19.43, 2400.0, 68.0),
        ]
        for idx, (lon, lat, elev, val) in enumerate(coords_est):
            cod = f"INT-{uuid.uuid4().hex[:5].upper()}-{idx}"
            er = await client.post(
                "/api/v1/estaciones",
                headers=headers,
                json={
                    "codigo": cod,
                    "nombre": f"Estación Interp {idx}",
                    "latitud": lat,
                    "longitud": lon,
                    "elevacion_msnm": elev,
                    "zona_id": zona_id,
                },
            )
            assert er.status_code == 201
            eid = er.json()["id"]
            estaciones_creadas.append(eid)

            mr = await client.post(
                "/api/v1/mediciones/contaminantes",
                headers=headers,
                json={
                    "estacion_id": eid,
                    "fecha_hora": "2026-12-03T12:00:00Z",
                    "contaminante": "PM2.5",
                    "valor": val,
                    "unidad": "ug/m3",
                },
            )
            assert mr.status_code == 201

        # 7. Interpolación IDW y Kriging
        for metodo in ("idw", "kriging"):
            interp = await client.post(
                "/api/v1/mapas/interpolar",
                headers=headers,
                json={
                    "contaminante": "PM2.5",
                    "fecha_hora": "2026-12-03T12:00:00Z",
                    "metodo": metodo,
                    "resolucion_malla": 10,
                    "zona_id": zona_id,
                },
            )
            assert interp.status_code == 200
            body = interp.json()
            assert len(body["mediciones_reales"]) == 3
            assert all(m["tipo_dato"] == "medido" for m in body["mediciones_reales"])
            assert len(body["superficie_interpolada"]) > 0
            assert all(s["tipo_dato"] == "estimado" for s in body["superficie_interpolada"])

        # Ventana sin datos debe devolver 422
        sin_datos = await client.post(
            "/api/v1/mapas/interpolar",
            headers=headers,
            json={
                "contaminante": "PM2.5",
                "fecha_hora": "2020-01-01T00:00:00Z",
                "metodo": "idw",
            },
        )
        assert sin_datos.status_code == 422

        # 8. Analítica: zonas críticas, comparar y correlación meteo
        zc = await client.get(
            "/api/v1/analitica/zonas-criticas",
            headers=headers,
            params={"contaminante": "PM2.5", "zona_id": zona_id},
        )
        assert zc.status_code == 200
        assert zc.json()["estadisticas"]["total_mediciones"] >= 3
        assert len(zc.json()["puntos_criticos"]) >= 1

        comp = await client.get(
            "/api/v1/analitica/comparar",
            headers=headers,
            params={
                "contaminante": "PM2.5",
                "fecha_inicio": "2026-12-01T00:00:00Z",
                "fecha_fin": "2026-12-04T00:00:00Z",
                "granularidad": "dia",
            },
        )
        assert comp.status_code == 200
        assert len(comp.json()["series"]) >= 1

        corr = await client.get(
            "/api/v1/analitica/correlacion-meteo",
            headers=headers,
            params={"contaminante": "PM2.5"},
        )
        assert corr.status_code == 200

        # Limpieza
        assert (await client.delete(f"/api/v1/dem/{dem_id}", headers=headers)).status_code == 204
        assert (
            await client.delete(f"/api/v1/puntos-geograficos/{punto_id}", headers=headers)
        ).status_code == 204
        assert (await client.delete(f"/api/v1/zonas/{zona_id}", headers=headers)).status_code == 204
