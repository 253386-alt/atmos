from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text



async def obtener_zonas_criticas(
    db: AsyncSession,
    contaminante: str,
    fecha_inicio: Optional[datetime] = None,
    fecha_fin: Optional[datetime] = None,
    zona_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    """RF-07: Estadísticas, ranking de estaciones y puntos críticos por contaminante."""

    filtros = "m.contaminante = :contaminante"
    parametros: Dict[str, Any] = {"contaminante": contaminante}

    if fecha_inicio:
        filtros += " AND m.fecha_hora >= :fecha_inicio"
        parametros["fecha_inicio"] = fecha_inicio
    if fecha_fin:
        filtros += " AND m.fecha_hora <= :fecha_fin"
        parametros["fecha_fin"] = fecha_fin
    if zona_id:
        filtros += " AND e.zona_id = :zona_id"
        parametros["zona_id"] = str(zona_id)

    # Estadísticas globales
    sql_estadisticas = f"""
    SELECT 
        MIN(m.valor) as minimo,
        MAX(m.valor) as maximo,
        AVG(m.valor) as promedio,
        STDDEV(m.valor) as desviacion_estandar,
        COUNT(*) as total_mediciones
    FROM mediciones m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {filtros} AND e.activo = true
    """.format(filtros=filtros)

    result = await db.execute(text(sql_estadisticas), parametros)
    fila = result.first()
    estadisticas = {
        "minimo": float(fila.minimo) if fila.minimo is not None else 0.0,
        "maximo": float(fila.maximo) if fila.maximo is not None else 0.0,
        "promedio": float(fila.promedio) if fila.promedio is not None else 0.0,
        "desviacion_estandar": float(fila.desviacion_estandar) if fila.desviacion_estandar is not None else 0.0,
        "total_mediciones": int(fila.total_mediciones) if fila.total_mediciones else 0,
    }

    # Ranking de estaciones por promedio
    sql_ranking = f"""
    SELECT 
        e.id as estacion_id,
        e.codigo,
        e.nombre,
        AVG(m.valor) as promedio,
        MAX(m.valor) as maximo
    FROM mediciones m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {filtros} AND e.activo = true
    GROUP BY e.id, e.codigo, e.nombre
    ORDER BY promedio DESC
    LIMIT 20
    """.format(filtros=filtros)

    result = await db.execute(text(sql_ranking), parametros)
    filas_ranking = result.all()

    # Obtener umbrales para clasificar nivel de alerta
    sql_umbrales = """
    SELECT nivel_alerta, valor_min, valor_max, color_hex
    FROM umbrales_configuracion
    WHERE contaminante = :contaminante
    ORDER BY valor_min
    """
    result_umb = await db.execute(text(sql_umbrales), {"contaminante": contaminante})
    umbrales = result_umb.all()

    def clasificar_nivel(valor: float) -> str:
        for u in umbrales:
            vmin = float(u.valor_min) if u.valor_min is not None else float("-inf")
            vmax = float(u.valor_max) if u.valor_max is not None else float("inf")
            if vmin <= valor <= vmax:
                return u.nivel_alerta
        return "CRITICO"

    ranking_estaciones = []
    for fila in filas_ranking:
        nivel = clasificar_nivel(float(fila.promedio))
        ranking_estaciones.append({
            "estacion_id": str(fila.estacion_id),
            "codigo": fila.codigo,
            "nombre": fila.nombre,
            "promedio": float(fila.promedio),
            "maximo": float(fila.maximo),
            "nivel_alerta": nivel,
        })

    # Puntos críticos (mediciones >= umbral CRITICO o ALTO)
    sql_puntos_criticos = f"""
    SELECT 
        e.longitud,
        e.latitud,
        m.valor,
        e.nombre as estacion_nombre
    FROM mediciones m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE {filtros} AND e.activo = true
    AND m.valor >= (
        SELECT COALESCE(MAX(valor_max), 0)
        FROM umbrales_configuracion
        WHERE contaminante = :contaminante AND nivel_alerta IN ('ALTO', 'CRITICO')
    )
    ORDER BY m.valor DESC
    LIMIT 100
    """.format(filtros=filtros)

    result = await db.execute(text(sql_puntos_criticos), parametros)
    filas_puntos = result.all()

    puntos_criticos = []
    for fila in filas_puntos:
        nivel = clasificar_nivel(float(fila.valor))
        puntos_criticos.append({
            "tipo_dato": "medido",
            "longitud": float(fila.longitud),
            "latitud": float(fila.latitud),
            "valor": float(fila.valor),
            "nivel_alerta": nivel,
            "referencia": fila.estacion_nombre,
        })

    return {
        "contaminante": contaminante,
        "unidad": "ug/m3",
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
) -> Dict[str, Any]:
    """RF-07: Comparación temporal usando date_trunc en PostgreSQL."""

    # Validar granularidad
    granularidades_validas = {"dia", "semana", "mes", "ano"}
    if granularidad not in granularidades_validas:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Granularidad no válida. Use: {", ".join(granularidades_validas)}"
        )

    # Mapeo a date_trunc de PostgreSQL
    trunc_map = {
        "dia": "day",
        "semana": "week",
        "mes": "month",
        "ano": "year",
    }
    trunc_unit = trunc_map[granularidad]

    sql = f"""
    SELECT 
        date_trunc('{trunc_unit}', m.fecha_hora) as periodo,
        AVG(m.valor) as promedio,
        MIN(m.valor) as minimo,
        MAX(m.valor) as maximo,
        COUNT(*) as cantidad
    FROM mediciones m
    JOIN estaciones e ON e.id = m.estacion_id
    WHERE m.contaminante = :contaminante
      AND e.activo = true
      AND m.fecha_hora >= :fecha_inicio
      AND m.fecha_hora <= :fecha_fin
    GROUP BY periodo
    ORDER BY periodo
    """.format(trunc_unit=trunc_unit)

    parametros = {
        "contaminante": contaminante,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
    }

    result = await db.execute(text(sql), parametros)
    filas = result.all()

    series = []
    for fila in filas:
        periodo_str = fila.periodo.isoformat() if hasattr(fila.periodo, "isoformat") else str(fila.periodo)
        series.append({
            "periodo": periodo_str,
            "promedio": float(fila.promedio),
            "minimo": float(fila.minimo),
            "maximo": float(fila.maximo),
            "cantidad": int(fila.cantidad),
        })

    # Calcular variación porcentual entre primera y última serie
    variacion_porcentual = 0.0
    if len(series) >= 2:
        primero = series[0]["promedio"]
        ultimo = series[-1]["promedio"]
        if primero != 0:
            variacion_porcentual = ((ultimo - primero) / primero) * 100

    # Obtener unidad
    sql_unidad = """
    SELECT DISTINCT m.unidad
    FROM mediciones m
    WHERE m.contaminante = :contaminante
    LIMIT 1
    """
    result_uni = await db.execute(text(sql_unidad), {"contaminante": contaminante})
    fila_uni = result_uni.first()
    unidad = fila_uni.unidad if fila_uni and fila_uni.unidad else "ug/m3"

    return {
        "contaminante": contaminante,
        "unidad": unidad,
        "granularidad": granularidad,
        "series": series,
        "variacion_porcentual": round(variacion_porcentual, 2),
    }


async def obtener_correlacion_meteo(
    db: AsyncSession,
    estacion_id: Optional[UUID] = None,
    fecha_inicio: Optional[datetime] = None,
    fecha_fin: Optional[datetime] = None,
    limite: int = 500,
) -> List[Dict[str, Any]]:
    """RF-08: JOIN temporal contaminantes ↔ meteorología por estación."""

    filtros = "mc.contaminante IS NOT NULL"
    parametros: Dict[str, Any] = {"limite": limite}

    if estacion_id:
        filtros += " AND mc.estacion_id = :estacion_id"
        parametros["estacion_id"] = str(estacion_id)
    if fecha_inicio:
        filtros += " AND mc.fecha_hora >= :fecha_inicio"
        parametros["fecha_inicio"] = fecha_inicio
    if fecha_fin:
        filtros += " AND mc.fecha_hora <= :fecha_fin"
        parametros["fecha_fin"] = fecha_fin

    sql = f"""
    SELECT 
        mc.fecha_hora,
        e.nombre as estacion_nombre,
        mc.valor as valor_contaminante,
        mc.unidad,
        mm.temperatura_c,
        mm.velocidad_viento,
        mm.unidad_viento,
        mm.direccion_viento_grados,
        mm.direccion_cardinal
    FROM mediciones mc
    JOIN estaciones e ON e.id = mc.estacion_id
    LEFT JOIN mediciones_meteorologicas mm ON mm.estacion_id = mc.estacion_id
        AND mm.fecha_hora = mc.fecha_hora
    WHERE {filtros} AND e.activo = true
    ORDER BY mc.fecha_hora DESC
    LIMIT :limite
    """.format(filtros=filtros)

    result = await db.execute(text(sql), parametros)
    filas = result.all()

    registros = []
    for fila in filas:
        direccion_cardinal = fila.direccion_cardinal
        if direccion_cardinal is None and fila.direccion_viento_grados is not None:
            direccion_cardinal = _grados_a_cardinal(float(fila.direccion_viento_grados))

        registros.append({
            "fecha_hora": fila.fecha_hora.isoformat() if hasattr(fila.fecha_hora, "isoformat") else str(fila.fecha_hora),
            "estacion_nombre": fila.estacion_nombre,
            "valor_contaminante": float(fila.valor_contaminante) if fila.valor_contaminante is not None else 0.0,
            "unidad": fila.unidad or "ug/m3",
            "temperatura_c": float(fila.temperatura_c) if fila.temperatura_c is not None else None,
            "velocidad_viento": float(fila.velocidad_viento) if fila.velocidad_viento is not None else None,
            "unidad_viento": fila.unidad_viento,
            "direccion_viento_grados": float(fila.direccion_viento_grados) if fila.direccion_viento_grados is not None else None,
            "direccion_cardinal": direccion_cardinal,
        })

    return registros


def _grados_a_cardinal(grados: float) -> str:
    """Convierte grados sexagesimales a punto cardinal."""
    cardinales = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
    indice = int((grados + 22.5) % 360 // 45)
    return cardinales[indice]
