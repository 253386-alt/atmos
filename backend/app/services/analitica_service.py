"""Servicio de analítica espacial, zonas críticas, comparación temporal y correlación meteo (RF-07, RF-08)."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.umbral import UmbralConfiguracion
from app.services.ingesta_service import grados_a_cardinal
from app.services.interpolacion_service import clasificar_contra_umbral


async def obtener_zonas_criticas(
    db: AsyncSession,
    contaminante: str,
    fecha_inicio: Optional[datetime] = None,
    fecha_fin: Optional[datetime] = None,
    zona_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    """RF-07: Estadísticas, ranking de estaciones y puntos críticos por contaminante."""
    umbral_res = await db.execute(
        select(UmbralConfiguracion).where(
            UmbralConfiguracion.contaminante == contaminante
        )
    )
    umbral = umbral_res.scalar_one_or_none()
    if umbral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No hay umbral configurado para '{contaminante}'.",
        )

    filtros = ["m.contaminante = :contaminante", "e.activa = true"]
    parametros: Dict[str, Any] = {"contaminante": contaminante}

    if fecha_inicio is not None:
        filtros.append("m.fecha_hora >= :fecha_inicio")
        parametros["fecha_inicio"] = fecha_inicio
    if fecha_fin is not None:
        filtros.append("m.fecha_hora <= :fecha_fin")
        parametros["fecha_fin"] = fecha_fin
    if zona_id is not None:
        filtros.append("e.zona_id = :zona_id")
        parametros["zona_id"] = str(zona_id)

    where_sql = " AND ".join(filtros)

    sql_estadisticas = f"""
    SELECT
        MIN(m.valor) AS minimo,
        MAX(m.valor) AS maximo,
        AVG(m.valor) AS promedio,
        STDDEV(m.valor) AS desviacion_estandar,
        COUNT(*) AS total_mediciones
    FROM mediciones_contaminantes m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {where_sql}
    """
    fila = (await db.execute(text(sql_estadisticas), parametros)).first()
    estadisticas = {
        "minimo": float(fila.minimo) if fila and fila.minimo is not None else 0.0,
        "maximo": float(fila.maximo) if fila and fila.maximo is not None else 0.0,
        "promedio": round(float(fila.promedio), 4)
        if fila and fila.promedio is not None
        else 0.0,
        "desviacion_estandar": round(float(fila.desviacion_estandar), 4)
        if fila and fila.desviacion_estandar is not None
        else 0.0,
        "total_mediciones": int(fila.total_mediciones) if fila and fila.total_mediciones else 0,
    }

    sql_ranking = f"""
    SELECT
        e.id AS estacion_id,
        e.codigo,
        e.nombre,
        AVG(m.valor) AS promedio,
        MAX(m.valor) AS maximo
    FROM mediciones_contaminantes m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {where_sql}
    GROUP BY e.id, e.codigo, e.nombre
    ORDER BY promedio DESC
    LIMIT 20
    """
    filas_ranking = (await db.execute(text(sql_ranking), parametros)).all()
    ranking_estaciones = []
    for r in filas_ranking:
        nivel, _ = clasificar_contra_umbral(float(r.promedio), umbral)
        ranking_estaciones.append(
            {
                "estacion_id": str(r.estacion_id),
                "codigo": r.codigo,
                "nombre": r.nombre,
                "promedio": round(float(r.promedio), 4),
                "maximo": float(r.maximo),
                "nivel_alerta": nivel,
            }
        )

    parametros_criticos = {
        **parametros,
        "nivel_critico": float(umbral.nivel_critico),
    }
    sql_puntos_criticos = f"""
    SELECT
        e.longitud,
        e.latitud,
        m.valor,
        e.codigo AS referencia
    FROM mediciones_contaminantes m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {where_sql}
      AND m.valor >= :nivel_critico
    ORDER BY m.valor DESC
    LIMIT 100
    """
    filas_puntos = (await db.execute(text(sql_puntos_criticos), parametros_criticos)).all()
    puntos_criticos = []
    for p in filas_puntos:
        nivel, _ = clasificar_contra_umbral(float(p.valor), umbral)
        puntos_criticos.append(
            {
                "tipo_dato": "medido",
                "longitud": float(p.longitud),
                "latitud": float(p.latitud),
                "valor": float(p.valor),
                "nivel_alerta": nivel,
                "referencia": p.referencia,
            }
        )

    return {
        "contaminante": contaminante,
        "unidad": umbral.unidad,
        "estadisticas": estadisticas,
        "ranking_estaciones": ranking_estaciones,
        "puntos_criticos": puntos_criticos,
    }


async def obtener_comparar(
    db: AsyncSession,
    contaminante: str,
    fecha_inicio: datetime,
    fecha_fin: datetime,
    granularidad: str = "dia",
    estacion_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    """RF-08: Comparación temporal usando date_trunc en PostgreSQL."""
    trunc_map = {
        "dia": "day",
        "semana": "week",
        "mes": "month",
        "anio": "year",
        "ano": "year",
    }
    trunc_unit = trunc_map.get(granularidad)
    if trunc_unit is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Granularidad no válida. Use: dia, semana, mes o anio.",
        )

    filtros = [
        "m.contaminante = :contaminante",
        "e.activa = true",
        "m.fecha_hora >= :fecha_inicio",
        "m.fecha_hora <= :fecha_fin",
    ]
    parametros: Dict[str, Any] = {
        "contaminante": contaminante,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
    }
    if estacion_id is not None:
        filtros.append("m.estacion_id = :estacion_id")
        parametros["estacion_id"] = str(estacion_id)

    where_sql = " AND ".join(filtros)
    sql = f"""
    SELECT
        date_trunc('{trunc_unit}', m.fecha_hora) AS periodo,
        AVG(m.valor) AS promedio,
        MIN(m.valor) AS minimo,
        MAX(m.valor) AS maximo,
        COUNT(*) AS cantidad
    FROM mediciones_contaminantes m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {where_sql}
    GROUP BY periodo
    ORDER BY periodo ASC
    """
    filas = (await db.execute(text(sql), parametros)).all()

    series = [
        {
            "periodo": fila.periodo.isoformat()
            if hasattr(fila.periodo, "isoformat")
            else str(fila.periodo),
            "promedio": round(float(fila.promedio), 4),
            "minimo": float(fila.minimo),
            "maximo": float(fila.maximo),
            "cantidad": int(fila.cantidad),
        }
        for fila in filas
    ]

    variacion_porcentual = 0.0
    if len(series) >= 2 and series[0]["promedio"] != 0:
        primero = series[0]["promedio"]
        ultimo = series[-1]["promedio"]
        variacion_porcentual = ((ultimo - primero) / primero) * 100.0

    umbral_res = await db.execute(
        select(UmbralConfiguracion.unidad).where(
            UmbralConfiguracion.contaminante == contaminante
        )
    )
    unidad = umbral_res.scalar_one_or_none() or "ug/m3"

    return {
        "contaminante": contaminante,
        "unidad": unidad,
        "granularidad": granularidad,
        "series": series,
        "variacion_porcentual": round(variacion_porcentual, 2),
    }


async def obtener_correlacion_meteo(
    db: AsyncSession,
    contaminante: Optional[str] = None,
    estacion_id: Optional[UUID] = None,
    fecha_inicio: Optional[datetime] = None,
    fecha_fin: Optional[datetime] = None,
    limite: int = 500,
) -> List[Dict[str, Any]]:
    """RF-05.7: JOIN temporal contaminantes <-> meteorología por estación."""
    filtros = ["e.activa = true"]
    parametros: Dict[str, Any] = {"limite": limite}

    if contaminante is not None:
        filtros.append("mc.contaminante = :contaminante")
        parametros["contaminante"] = contaminante
    if estacion_id is not None:
        filtros.append("mc.estacion_id = :estacion_id")
        parametros["estacion_id"] = str(estacion_id)
    if fecha_inicio is not None:
        filtros.append("mc.fecha_hora >= :fecha_inicio")
        parametros["fecha_inicio"] = fecha_inicio
    if fecha_fin is not None:
        filtros.append("mc.fecha_hora <= :fecha_fin")
        parametros["fecha_fin"] = fecha_fin

    where_sql = " AND ".join(filtros)
    sql = f"""
    SELECT
        mc.fecha_hora,
        e.nombre AS estacion_nombre,
        mc.valor AS valor_contaminante,
        mc.unidad,
        mm.temperatura_c,
        mm.velocidad_viento,
        mm.unidad_viento,
        mm.direccion_viento_grados,
        mm.direccion_cardinal
    FROM mediciones_contaminantes mc
    JOIN estaciones e ON e.id = mc.estacion_id
    LEFT JOIN mediciones_meteorologicas mm
      ON mm.estacion_id = mc.estacion_id
     AND mm.fecha_hora = mc.fecha_hora
    WHERE {where_sql}
    ORDER BY mc.fecha_hora DESC
    LIMIT :limite
    """
    filas = (await db.execute(text(sql), parametros)).all()

    registros = []
    for fila in filas:
        cardinal = fila.direccion_cardinal
        if cardinal is None and fila.direccion_viento_grados is not None:
            cardinal = grados_a_cardinal(float(fila.direccion_viento_grados))

        registros.append(
            {
                "fecha_hora": fila.fecha_hora,
                "estacion_nombre": fila.estacion_nombre,
                "valor_contaminante": float(fila.valor_contaminante),
                "unidad": fila.unidad or "ug/m3",
                "temperatura_c": float(fila.temperatura_c)
                if fila.temperatura_c is not None
                else None,
                "velocidad_viento": float(fila.velocidad_viento)
                if fila.velocidad_viento is not None
                else None,
                "unidad_viento": fila.unidad_viento,
                "direccion_viento_grados": float(fila.direccion_viento_grados)
                if fila.direccion_viento_grados is not None
                else None,
                "direccion_cardinal": cardinal,
            }
        )

    return registros
