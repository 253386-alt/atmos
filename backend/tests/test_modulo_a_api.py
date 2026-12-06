"""Pruebas de integración HTTP del Módulo A (Auth, RBAC, Estaciones, Mediciones, Umbrales)."""

import uuid

import httpx
import pytest

from app.main import app


@pytest.mark.asyncio
async def test_flujo_completo_modulo_a() -> None:
    """Valida health, login, RBAC, estaciones, ingesta manual/CSV, meteorología y umbrales."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health check
        health = await client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # 2. Acceso sin token debe devolver 401
        no_auth = await client.get("/api/v1/estaciones")
        assert no_auth.status_code == 401

        # 3. Login con admin inicial de seed.sql
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@atmosmap.org", "password": "AdminAtmos2026!"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        assert login.json()["usuario"]["rol"] == "administrador"
        headers = {"Authorization": f"Bearer {token}"}

        # 4. Consultar umbrales iniciales (6 contaminantes)
        umbrales = await client.get("/api/v1/umbrales", headers=headers)
        assert umbrales.status_code == 200
        assert len(umbrales.json()) == 6

        # 5. Crear estación de prueba con código único
        codigo_test = f"TST-{uuid.uuid4().hex[:6].upper()}"
        est_resp = await client.post(
            "/api/v1/estaciones",
            headers=headers,
            json={
                "codigo": codigo_test,
                "nombre": "Estación Integración",
                "latitud": 19.432608,
                "longitud": -99.133209,
                "elevacion_msnm": 2240.5,
            },
        )
        assert est_resp.status_code == 201
        estacion_id = est_resp.json()["id"]

        # 6. Registrar medición manual válida y otra fuera de rango (422)
        med_ok = await client.post(
            "/api/v1/mediciones/contaminantes",
            headers=headers,
            json={
                "estacion_id": estacion_id,
                "fecha_hora": "2026-12-01T10:00:00Z",
                "contaminante": "PM2.5",
                "valor": 28.45,
                "unidad": "ug/m3",
            },
        )
        assert med_ok.status_code == 201
        assert med_ok.json()["tipo_dato"] == "medido"
        med_id = med_ok.json()["id"]

        med_bad = await client.post(
            "/api/v1/mediciones/contaminantes",
            headers=headers,
            json={
                "estacion_id": estacion_id,
                "fecha_hora": "2026-12-01T11:00:00Z",
                "contaminante": "PM2.5",
                "valor": 9999.0,
                "unidad": "ug/m3",
            },
        )
        assert med_bad.status_code == 422

        # 7. Importar CSV con una fila válida y una con estación inexistente
        csv_content = (
            "codigo_estacion,fecha_hora,contaminante,valor,unidad\n"
            f"{codigo_test},2026-12-01T12:00:00Z,PM10,75.5,ug/m3\n"
            "NO-EXISTE,2026-12-01T12:00:00Z,PM10,50.0,ug/m3\n"
        ).encode("utf-8")
        imp_resp = await client.post(
            "/api/v1/mediciones/importar",
            headers=headers,
            files={"file": ("test.csv", csv_content, "text/csv")},
        )
        assert imp_resp.status_code == 200
        assert imp_resp.json()["insertados"] == 1
        assert len(imp_resp.json()["errores"]) == 1

        # 8. Registrar meteorología con derivación automática de dirección cardinal
        met_resp = await client.post(
            "/api/v1/mediciones/meteorologia",
            headers=headers,
            json={
                "estacion_id": estacion_id,
                "fecha_hora": "2026-12-01T12:00:00Z",
                "temperatura_c": 23.5,
                "velocidad_viento": 4.2,
                "unidad_viento": "m/s",
                "direccion_viento_grados": 90.0,
            },
        )
        assert met_resp.status_code == 201
        assert met_resp.json()["direccion_cardinal"] == "E"

        # 9. Verificar historial de estación
        hist = await client.get(f"/api/v1/estaciones/{estacion_id}/historial", headers=headers)
        assert hist.status_code == 200
        assert len(hist.json()["eventos"]) >= 1
        assert len(hist.json()["ultimas_contaminantes"]) >= 2

        # Limpieza de medición manual (el resto se conserva o desactiva estación)
        del_med = await client.delete(
            f"/api/v1/mediciones/contaminantes/{med_id}", headers=headers
        )
        assert del_med.status_code == 200

        # 10. Intentar desactivar al último administrador (debe fallar con 400)
        me = await client.get("/api/v1/auth/perfil", headers=headers)
        admin_id = me.json()["id"]
        patch_self = await client.patch(
            f"/api/v1/usuarios/{admin_id}",
            headers=headers,
            json={"activo": False},
        )
        assert patch_self.status_code == 400
        assert "último administrador activo" in patch_self.json()["detail"]

        delete_self = await client.delete(
            f"/api/v1/usuarios/{admin_id}", headers=headers
        )
        assert delete_self.status_code == 400
        assert "último administrador activo" in delete_self.json()["detail"]

        # 11. Intentar cambiar rol del último administrador (debe fallar con 400)
        patch_rol = await client.patch(
            f"/api/v1/usuarios/{admin_id}",
            headers=headers,
            json={"rol": "tecnico_ambiental"},
        )
        assert patch_rol.status_code == 400
        assert "último administrador activo" in patch_rol.json()["detail"]
