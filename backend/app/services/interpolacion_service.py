"""Servicio de interpolación espacial IDW y Kriging Ordinario con NumPy float64 (RF-06)."""

from datetime import datetime, timedelta
from decimal import Decimal
import json
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, status
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point, shape
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.estacion import Estacion
from app.models.geografia import ZonaEstudio
from app.models.medicion import MedicionContaminante
from app.models.umbral import UmbralConfiguracion
from app.schemas.interpolacion import (
    InterpolacionRequest,
    InterpolacionResponse,
    MedicionReal,
    NivelUmbrales,
    SuperficieInterpolada,
)
from app.services.ingesta_service import normalizar_concentracion


def clasificar_contra_umbral(valor: float, umbral: UmbralConfiguracion) -> tuple[str, str]:
    """Clasifica una concentración contra los umbrales de la tabla umbrales_configuracion."""
    if valor < float(umbral.nivel_moderado):
        return "BUENO", "#00E400"
    if valor < float(umbral.nivel_alto):
        return "MODERADO", "#FFFF00"
    if valor < float(umbral.nivel_critico):
        return "ALTO", "#FF7E00"
    return "CRITICO", "#FF0000"


def idw_interpolar(
    coords_est: np.ndarray,
    valores: np.ndarray,
    elevaciones: np.ndarray,
    puntos_rejilla: np.ndarray,
    potencia: float = 2.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Calcula IDW para concentraciones y elevación aproximada usando cKDTree."""
    tree = cKDTree(coords_est)
    k = min(len(coords_est), 8)
    distancias, indices = tree.query(puntos_rejilla, k=k)
    if k == 1:
        distancias = distancias[:, np.newaxis]
        indices = indices[:, np.newaxis]

    distancias = np.asarray(distancias, dtype=np.float64)
    n_pts = puntos_rejilla.shape[0]
    valores_est = np.empty(n_pts, dtype=np.float64)
    elev_est = np.empty(n_pts, dtype=np.float64)

    for i in range(n_pts):
        d = distancias[i]
        idx = indices[i]
        if np.any(d == 0.0):
            pos_cero = int(idx[np.argmin(d)])
            valores_est[i] = float(valores[pos_cero])
            elev_est[i] = float(elevaciones[pos_cero])
        else:
            pesos = 1.0 / np.power(d, potencia)
            suma_pesos = np.sum(pesos)
            valores_est[i] = float(np.sum(pesos * valores[idx]) / suma_pesos)
            elev_est[i] = float(np.sum(pesos * elevaciones[idx]) / suma_pesos)

    return valores_est, elev_est


def kriging_interpolar(
    coords_est: np.ndarray,
    valores: np.ndarray,
    puntos_rejilla: np.ndarray,
    modelo_variograma: str = "spherical",
) -> tuple[np.ndarray, np.ndarray]:
    """Ejecuta Kriging Ordinario con PyKrige en coordenadas geográficas."""
    from pykrige.ok import OrdinaryKriging

    # Si todas las estaciones tienen exactamente el mismo valor, varianza es 0 y valor es constante
    if np.allclose(valores, valores[0]):
        n_pts = puntos_rejilla.shape[0]
        return np.full(n_pts, float(valores[0]), dtype=np.float64), np.zeros(
            n_pts, dtype=np.float64
        )

    ok = OrdinaryKriging(
        coords_est[:, 0],
        coords_est[:, 1],
        valores,
        variogram_model=modelo_variograma,
        coordinates_type="geographic",
        verbose=False,
        enable_plotting=False,
    )
    z_est, ss_est = ok.execute(
        "points",
        puntos_rejilla[:, 0].astype(np.float64),
        puntos_rejilla[:, 1].astype(np.float64),
    )
    return np.asarray(z_est, dtype=np.float64), np.asarray(ss_est, dtype=np.float64)


def _generar_rejilla(
    coords_est: np.ndarray,
    resolucion_malla: int,
    poligono_geojson: Optional[dict] = None,
) -> tuple[np.ndarray, list[float], float]:
    """Genera coordenadas (lon, lat) de la rejilla regular y su cell_size_deg."""
    if poligono_geojson is not None:
        poligono = shape(poligono_geojson)
        min_lon, min_lat, max_lon, max_lat = poligono.bounds
    else:
        min_lon = float(np.min(coords_est[:, 0]))
        max_lon = float(np.max(coords_est[:, 0]))
        min_lat = float(np.min(coords_est[:, 1]))
        max_lat = float(np.max(coords_est[:, 1]))

        span_lon = max(max_lon - min_lon, 0.02)
        span_lat = max(max_lat - min_lat, 0.02)
        min_lon -= span_lon * 0.10
        max_lon += span_lon * 0.10
        min_lat -= span_lat * 0.10
        max_lat += span_lat * 0.10
        poligono = None

    lons = np.linspace(min_lon, max_lon, resolucion_malla, dtype=np.float64)
    lats = np.linspace(min_lat, max_lat, resolucion_malla, dtype=np.float64)
    cell_size_deg = float(
        max(
            (max_lon - min_lon) / max(resolucion_malla - 1, 1),
            (max_lat - min_lat) / max(resolucion_malla - 1, 1),
        )
    )

    puntos: list[tuple[float, float]] = []
    for lon in lons:
        for lat in lats:
            if poligono is None or poligono.contains(Point(float(lon), float(lat))):
                puntos.append((round(float(lon), 6), round(float(lat), 6)))

    if not puntos:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No se pudieron generar puntos de rejilla dentro de la zona especificada.",
        )

    return (
        np.array(puntos, dtype=np.float64),
        [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)],
        round(cell_size_deg, 6),
    )


async def ejecutar_interpolacion_desde_bd(
    db: AsyncSession,
    request: InterpolacionRequest,
) -> InterpolacionResponse:
    """Consulta mediciones reales en PostGIS e interpola la superficie con IDW o Kriging."""
    umbral_res = await db.execute(
        select(UmbralConfiguracion).where(
            UmbralConfiguracion.contaminante == request.contaminante
        )
    )
    umbral = umbral_res.scalar_one_or_none()
    if umbral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe configuración de umbral para '{request.contaminante}'.",
        )

    ventana_inicio = request.fecha_hora - timedelta(minutes=request.tolerancia_minutos)
    ventana_fin = request.fecha_hora + timedelta(minutes=request.tolerancia_minutos)

    stmt = (
        select(
            Estacion.id,
            Estacion.codigo,
            Estacion.nombre,
            Estacion.longitud,
            Estacion.latitud,
            Estacion.elevacion_msnm,
            MedicionContaminante.valor,
            MedicionContaminante.unidad,
            MedicionContaminante.fecha_hora,
        )
        .join(MedicionContaminante, MedicionContaminante.estacion_id == Estacion.id)
        .where(
            Estacion.activa.is_(True),
            MedicionContaminante.contaminante == request.contaminante,
            MedicionContaminante.fecha_hora >= ventana_inicio,
            MedicionContaminante.fecha_hora <= ventana_fin,
        )
    )
    if request.zona_id is not None:
        stmt = stmt.where(Estacion.zona_id == request.zona_id)

    filas = (await db.execute(stmt)).all()

    # Seleccionar la medición más cercana a request.fecha_hora por estación
    por_estacion: dict[UUID, Any] = {}
    for fila in filas:
        prev = por_estacion.get(fila.id)
        if prev is None or abs(fila.fecha_hora - request.fecha_hora) < abs(
            prev.fecha_hora - request.fecha_hora
        ):
            por_estacion[fila.id] = fila

    if len(por_estacion) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Datos insuficientes para interpolar: se requieren al menos 3 estaciones "
                f"activas con lecturas en la ventana temporal (se encontraron {len(por_estacion)})."
            ),
        )

    poligono_geojson: Optional[dict] = None
    if request.zona_id is not None:
        zona_res = await db.execute(
            select(func.ST_AsGeoJSON(ZonaEstudio.poligono)).where(
                ZonaEstudio.id == request.zona_id
            )
        )
        zona_raw = zona_res.scalar_one_or_none()
        if zona_raw is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"La zona de estudio {request.zona_id} no existe.",
            )
        poligono_geojson = json.loads(zona_raw)

    estaciones_list = list(por_estacion.values())
    mediciones_reales: list[MedicionReal] = []
    coords_lista: list[tuple[float, float]] = []
    valores_lista: list[float] = []
    elevaciones_lista: list[float] = []

    for est in estaciones_list:
        valor_norm = float(
            normalizar_concentracion(
                contaminante=request.contaminante,
                valor=Decimal(str(est.valor)),
                unidad_origen=est.unidad,
                unidad_destino=umbral.unidad,
            )
        )
        nivel, color = clasificar_contra_umbral(valor_norm, umbral)
        lon_f = float(est.longitud)
        lat_f = float(est.latitud)
        elev_f = float(est.elevacion_msnm)

        coords_lista.append((lon_f, lat_f))
        valores_lista.append(valor_norm)
        elevaciones_lista.append(elev_f)

        mediciones_reales.append(
            MedicionReal(
                tipo_dato="medido",
                estacion_id=est.id,
                codigo=est.codigo,
                nombre=est.nombre,
                longitud=lon_f,
                latitud=lat_f,
                elevacion_msnm=elev_f,
                valor=round(valor_norm, 6),
                nivel_alerta=nivel,
                color_hex=color,
            )
        )

    coords_np = np.array(coords_lista, dtype=np.float64)
    valores_np = np.array(valores_lista, dtype=np.float64)
    elevaciones_np = np.array(elevaciones_lista, dtype=np.float64)

    puntos_rejilla, bbox, cell_size_deg = _generar_rejilla(
        coords_np, request.resolucion_malla, poligono_geojson
    )

    # Estimación de elevación por IDW para posicionar las celdas en 3D
    valores_idw, elev_estimadas = idw_interpolar(
        coords_np,
        valores_np,
        elevaciones_np,
        puntos_rejilla,
        potencia=request.potencia_idw,
    )

    if request.metodo == "idw":
        valores_est = valores_idw
        varianzas: Optional[np.ndarray] = None
    else:
        variograma = request.modelo_variograma or "spherical"
        valores_est, varianzas = kriging_interpolar(
            coords_np, valores_np, puntos_rejilla, modelo_variograma=variograma
        )

    superficie_interpolada: list[SuperficieInterpolada] = []
    for idx in range(puntos_rejilla.shape[0]):
        val_est = float(np.maximum(0.0, valores_est[idx]))
        var_est = float(varianzas[idx]) if varianzas is not None else None
        nivel, color = clasificar_contra_umbral(val_est, umbral)
        superficie_interpolada.append(
            SuperficieInterpolada(
                tipo_dato="estimado",
                longitud=float(puntos_rejilla[idx, 0]),
                latitud=float(puntos_rejilla[idx, 1]),
                elevacion_msnm=round(float(elev_estimadas[idx]), 2),
                valor=round(val_est, 6),
                varianza=round(var_est, 6) if var_est is not None else None,
                nivel_alerta=nivel,
                color_hex=color,
            )
        )

    return InterpolacionResponse(
        contaminante=request.contaminante,
        unidad=umbral.unidad,
        metodo=request.metodo,
        fecha_hora=request.fecha_hora,
        bbox=bbox,
        cell_size_deg=cell_size_deg,
        umbrales=NivelUmbrales(
            nivel_moderado=float(umbral.nivel_moderado),
            nivel_alto=float(umbral.nivel_alto),
            nivel_critico=float(umbral.nivel_critico),
        ),
        mediciones_reales=mediciones_reales,
        superficie_interpolada=superficie_interpolada,
    )
