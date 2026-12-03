import math
from typing import List, Tuple, Optional, Dict, Any

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point, Polygon

from app.core.config import settings
from app.schemas.interpolacion import (
    MetodoInterpolacion,
    NivelAlerta,
    MedicionReal,
    PuntoInterpolado,
    ResultadoInterpolacion,
    ClasificacionUmbral,
)


UMBRALES_CONFIG = {
    "BUENO": {"color": "#00E400", "maximo": 12.0},
    "MODERADO": {"color": "#FFFF00", "maximo": 35.4},
    "ALTO": {"color": "#FF7E00", "maximo": 55.4},
    "CRITICO": {"color": "#FF0000", "maximo": float("inf")},
}


def clasificar_valor(valor: float, umbrales: Optional[Dict[str, Any]] = None) -> ClasificacionUmbral:
    """Clasifica un valor de concentracion contra los umbrales configurados."""
    if umbrales is None:
        umbrales = UMBRALES_CONFIG
    for nivel in ("BUENO", "MODERADO", "ALTO", "CRITICO"):
        config = umbrales[nivel]
        if valor <= config["maximo"]:
            return ClasificacionUmbral(
                nivel=nivel,
                color_hex=config["color"],
            )
    return ClasificacionUmbral(nivel="CRITICO", color_hex="#FF0000")


def validar_minimo_estaciones(estaciones: List[Dict[str, Any]]) -> None:
    """Valida que haya al menos 3 estaciones para interpolar."""
    if len(estaciones) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Se requieren al menos 3 estaciones activas para interpolar. "
                f"Se encontraron {len(estaciones)}."
            )
        )
from fastapi import HTTPException, status


def idw_interpolar(
    estaciones: List[Dict[str, Any]],
    puntos_rejilla: List[Tuple[float, float]],
    potencia: float = 2.0,
) -> List[Optional[float]]:
    """Interpolacion IDW (Distancia Ponderada Inversa) usando cKDTree."""
    coords = np.array([(e["longitud"], e["latitud"]) for e in estaciones], dtype=np.float64)
    valores = np.array([e["valor"] for e in estaciones], dtype=np.float64)
    tree = cKDTree(coords)

    resultados: List[Optional[float]] = []
    for lon, lat in puntos_rejilla:
        punto = np.array([lon, lat], dtype=np.float64)
        distancias, indices = tree.query(punto, k=min(len(estaciones), 8))
        distancias = np.atleast_1d(distancias).astype(np.float64)
        indices = np.atleast_1d(indices).astype(int)

        if np.any(distancias == 0):
            idx_cero = int(indices[np.argmin(distancias)])
            resultados.append(float(valores[idx_cero]))
            continue

        pesos = 1.0 / (distancias ** potencia)
        valor_estimado = float(np.sum(pesos * valores[indices]) / np.sum(pesos))
        resultados.append(valor_estimado)

    return resultados


def kriging_interpolar(
    estaciones: List[Dict[str, Any]],
    puntos_rejilla: List[Tuple[float, float]],
    modelo_variograma: str = "linear",
) -> Tuple[List[Optional[float]], List[Optional[float]]]:
    """Interpolacion Kriging Ordinario usando pykrige. Retorna valores y varianzas."""
    try:
        from pykrige.ok import OrdinaryKriging
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="pykrige no esta instalado. Kriging no disponible."
        )

    coords = np.array([(e["longitud"], e["latitud"]) for e in estaciones], dtype=np.float64)
    valores = np.array([e["valor"] for e in estaciones], dtype=np.float64)

    ok = OrdinaryKriging(
        coords[:, 0],
        coords[:, 1],
        valores,
        variogram_model=modelo_variograma,
        coordinates_type="geographic",
        verbose=False,
        enable_plotting=False,
    )

    valores_est: List[Optional[float]] = []
    varianzas: List[Optional[float]] = []

    for lon, lat in puntos_rejilla:
        try:
            z, ss = ok.execute("points", np.array([lon]), np.array([lat]))
            valores_est.append(float(z[0][0]))
            varianzas.append(float(ss[0][0]))
        except Exception:
            valores_est.append(None)
            varianzas.append(None)

    return valores_est, varianzas


def generar_rejilla_dentro_poligono(
    poligono_coords: List[Tuple[float, float]],
    resolucion_malla: float,
    margen_grados: float = 0.05,
) -> List[Tuple[float, float]]:
    """Genera puntos de rejilla dentro de un poligono (zona de estudio)."""
    poligono = Polygon(poligono_coords)
    minx, miny, maxx, maxy = poligono.bounds
    minx -= margen_grados
    miny -= margen_grados
    maxx += margen_grados
    maxy += margen_grados

    puntos: List[Tuple[float, float]] = []
    lon = minx
    while lon <= maxx:
        lat = miny
        while lat <= maxy:
            punto = Point(lon, lat)
            if poligono.contains(punto):
                puntos.append((round(lon, 6), round(lat, 6)))
            lat += resolucion_malla
        lon += resolucion_malla

    return puntos


def generar_rejilla_bbox(
    estaciones: List[Dict[str, Any]],
    resolucion_malla: float,
    margen_porcentaje: float = 0.10,
) -> List[Tuple[float, float]]:
    """Genera rejilla dentro del bbox de las estaciones con margen del 10%."""
    lons = [e["longitud"] for e in estaciones]
    lats = [e["latitud"] for e in estaciones]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)

    rango_lon = max_lon - min_lon
    rango_lat = max_lat - min_lat
    min_lon -= rango_lon * margen_porcentaje
    max_lon += rango_lon * margen_porcentaje
    min_lat -= rango_lat * margen_porcentaje
    max_lat += rango_lat * margen_porcentaje

    puntos: List[Tuple[float, float]] = []
    lon = min_lon
    while lon <= max_lon:
        lat = min_lat
        while lat <= max_lat:
            puntos.append((round(lon, 6), round(lat, 6)))
            lat += resolucion_malla
        lon += resolucion_malla

    return puntos


def ejecutar_interpolacion(
    estaciones: List[Dict[str, Any]],
    contaminante: str,
    metodo: MetodoInterpolacion,
    resolucion_malla: float,
    potencia_idw: Optional[float] = 2.0,
    modelo_variograma: Optional[str] = "linear",
    poligono_zona: Optional[List[Tuple[float, float]]] = None,
    umbrales: Optional[Dict[str, Any]] = None,
) -> ResultadoInterpolacion:
    """Ejecuta interpolacion espacial completa: valida, interpila y clasifica."""
    validar_minimo_estaciones(estaciones)

    # Generar rejilla
    if poligono_zona:
        puntos_rejilla = generar_rejilla_dentro_poligono(poligono_zona, resolucion_malla)
    else:
        puntos_rejilla = generar_rejilla_bbox(estaciones, resolucion_malla)

    if not puntos_rejilla:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No se pudo generar rejilla de interpolacion. Verifique la zona o las estaciones."
        )

    # Mediciones reales (estaciones)
    mediciones_reales: List[MedicionReal] = []
    for e in estaciones:
        clasificacion = clasificar_valor(e["valor"], umbrales)
        mediciones_reales.append(MedicionReal(
            estacion_id=e["id"],
            nombre=e.get("nombre", ""),
            latitud=e["latitud"],
            longitud=e["longitud"],
            valor=float(e["valor"]),
            unidad=e.get("unidad", "ug/m3"),
            tipo_dato="medido",
            nivel_alerta=clasificacion.nivel,
            color_hex=clasificacion.color_hex,
            fecha_hora=e.get("fecha_hora"),
        ))

    # Interpolacion
    if metodo == MetodoInterpolacion.IDW:
        valores_estimados = idw_interpolar(estaciones, puntos_rejilla, potencia_idw or 2.0)
        varianzas = [None] * len(puntos_rejilla)
    elif metodo == MetodoInterpolacion.KRIGING:
        valores_estimados, varianzas = kriging_interpolar(estaciones, puntos_rejilla, modelo_variograma or "linear")
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Metodo de interpolacion no soportado: {metodo}"
        )

    # Superficie interpolada (estimados)
    superficie_interpolada: List[PuntoInterpolado] = []
    for i, (lon, lat) in enumerate(puntos_rejilla):
        valor = valores_estimados[i]
        varianza = varianzas[i] if varianzas else None
        if valor is None:
            continue
        clasificacion = clasificar_valor(valor, umbrales)
        superficie_interpolada.append(PuntoInterpolado(
            latitud=lat,
            longitud=lon,
            valor=valor,
            unidad=estaciones[0].get("unidad", "ug/m3"),
            tipo_dato="estimado",
            metodo=metodo,
            nivel_alerta=clasificacion.nivel,
            color_hex=clasificacion.color_hex,
            varianza=varianza,
        ))

    return ResultadoInterpolacion(
        contaminante=contaminante,
        metodo=metodo,
        resolucion_malla=resolucion_malla,
        estaciones_utilizadas=len(estaciones),
        puntos_rejilla=len(puntos_rejilla),
        mediciones_reales=mediciones_reales,
        superficie_interpolada=superficie_interpolada,
    )
