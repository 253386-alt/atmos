"""Servicio de ingesta, conversión de unidades, validación de umbrales y carga masiva."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
import uuid

from fastapi import HTTPException, status
import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.estacion import Estacion
from app.models.medicion import MedicionContaminante
from app.models.umbral import UmbralConfiguracion
from app.schemas.medicion import ImportacionErrorItem, ImportacionResponse

PESOS_MOLECULARES: dict[str, Decimal] = {
    "NO2": Decimal("46.01"),
    "SO2": Decimal("64.07"),
    "CO": Decimal("28.01"),
    "O3": Decimal("48.00"),
}
VOLUMEN_MOLAR_25C_1ATM = Decimal("24.45")
CUANTIZACION_6 = Decimal("0.000001")
CARDINALES = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")
COLUMNAS_REQUERIDAS = {
    "codigo_estacion",
    "fecha_hora",
    "contaminante",
    "valor",
    "unidad",
}
CONTAMINANTES_VALIDOS = {"PM2.5", "PM10", "NO2", "SO2", "CO", "O3"}
UNIDADES_VALIDAS = {"ug/m3", "ppm"}


def normalizar_concentracion(
    contaminante: str,
    valor: Decimal,
    unidad_origen: str,
    unidad_destino: str,
) -> Decimal:
    """Convierte concentraciones entre ppm y ug/m3 (25 °C, 1 atm) con 6 decimales."""
    if contaminante in ("PM2.5", "PM10") and unidad_origen != "ug/m3":
        raise ValueError(
            f"El material particulado {contaminante} solo admite la unidad 'ug/m3'."
        )

    if unidad_origen == unidad_destino:
        return valor.quantize(CUANTIZACION_6, rounding=ROUND_HALF_UP)

    peso = PESOS_MOLECULARES.get(contaminante)
    if peso is None:
        raise ValueError(
            f"No es posible convertir '{unidad_origen}' a '{unidad_destino}' para {contaminante}."
        )

    if unidad_origen == "ppm" and unidad_destino == "ug/m3":
        convertido = valor * (peso / VOLUMEN_MOLAR_25C_1ATM) * Decimal("1000")
    elif unidad_origen == "ug/m3" and unidad_destino == "ppm":
        convertido = (valor / Decimal("1000")) * (VOLUMEN_MOLAR_25C_1ATM / peso)
    else:
        raise ValueError(f"Conversión no soportada: {unidad_origen} -> {unidad_destino}.")

    return convertido.quantize(CUANTIZACION_6, rounding=ROUND_HALF_UP)


def grados_a_cardinal(grados: Decimal | float | None) -> str | None:
    """Convierte dirección del viento en grados [0, 360] a punto cardinal en español."""
    if grados is None:
        return None
    val = float(grados) % 360.0
    indice = int((val + 22.5) // 45.0) % 8
    return CARDINALES[indice]


def validar_rango_umbral(
    contaminante: str,
    valor: Decimal,
    unidad: str,
    umbral: UmbralConfiguracion,
) -> Decimal:
    """Normaliza la unidad al umbral canónico y valida que esté dentro del rango permitido."""
    valor_canonico = normalizar_concentracion(
        contaminante=contaminante,
        valor=valor,
        unidad_origen=unidad,
        unidad_destino=umbral.unidad,
    )
    if (
        valor_canonico < umbral.rango_min_valido
        or valor_canonico > umbral.rango_max_valido
    ):
        raise ValueError(
            f"Valor {valor_canonico} {umbral.unidad} fuera del rango válido "
            f"[{umbral.rango_min_valido}, {umbral.rango_max_valido}] para {contaminante}."
        )
    return valor_canonico


def _parse_fecha_utc(raw_fecha: object) -> datetime:
    if pd.isna(raw_fecha):
        raise ValueError("La fecha_hora es obligatoria.")
    ts = pd.to_datetime(raw_fecha, utc=True, errors="raise")
    dt = ts.to_pydatetime()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def procesar_archivo_mediciones(
    file_bytes: bytes,
    filename: str,
    registrado_por: uuid.UUID,
    db: AsyncSession,
) -> ImportacionResponse:
    """Procesa un archivo CSV o Excel de mediciones de contaminantes fila por fila."""
    lower_name = (filename or "").lower()
    if lower_name.endswith(".csv"):
        origen_dato = "csv"
        try:
            df = pd.read_csv(io.BytesIO(file_bytes))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No se pudo leer el archivo CSV: {exc}",
            ) from exc
    elif lower_name.endswith((".xlsx", ".xls")):
        origen_dato = "excel"
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No se pudo leer el archivo Excel: {exc}",
            ) from exc
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no soportado. Sube un archivo .csv, .xlsx o .xls.",
        )

    df.columns = [str(c).strip().lower() for c in df.columns]
    faltantes = COLUMNAS_REQUERIDAS - set(df.columns)
    if faltantes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Faltan columnas requeridas en el archivo: {', '.join(sorted(faltantes))}.",
        )

    estaciones_res = await db.execute(select(Estacion.codigo, Estacion.id))
    mapa_estaciones = {codigo.upper(): est_id for codigo, est_id in estaciones_res.all()}

    umbrales_res = await db.execute(select(UmbralConfiguracion))
    mapa_umbrales = {u.contaminante: u for u in umbrales_res.scalars().all()}

    registros_validos: list[dict] = []
    errores: list[ImportacionErrorItem] = []

    for idx, row in df.iterrows():
        fila_num = int(idx) + 2
        try:
            codigo = str(row["codigo_estacion"]).strip().upper()
            estacion_id = mapa_estaciones.get(codigo)
            if estacion_id is None:
                raise ValueError(f"La estación '{codigo}' no existe.")

            contaminante = str(row["contaminante"]).strip().upper()
            if contaminante not in CONTAMINANTES_VALIDOS:
                raise ValueError(f"Contaminante '{contaminante}' no soportado.")

            unidad = str(row["unidad"]).strip()
            if unidad not in UNIDADES_VALIDAS:
                raise ValueError(f"Unidad '{unidad}' inválida (use 'ug/m3' o 'ppm').")

            try:
                valor_dec = Decimal(str(row["valor"]).strip())
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"Valor numérico inválido: '{row['valor']}'.") from exc

            if valor_dec < 0:
                raise ValueError("El valor de concentración no puede ser negativo.")

            fecha_dt = _parse_fecha_utc(row["fecha_hora"])

            umbral = mapa_umbrales.get(contaminante)
            if umbral is None:
                raise ValueError(f"No hay umbral configurado para '{contaminante}'.")

            valor_canonico = validar_rango_umbral(
                contaminante=contaminante,
                valor=valor_dec,
                unidad=unidad,
                umbral=umbral,
            )

            registros_validos.append(
                {
                    "estacion_id": estacion_id,
                    "fecha_hora": fecha_dt,
                    "contaminante": contaminante,
                    "valor": valor_canonico,
                    "unidad": umbral.unidad,
                    "origen_dato": origen_dato,
                    "registrado_por": registrado_por,
                }
            )
        except Exception as exc:
            errores.append(ImportacionErrorItem(fila=fila_num, motivo=str(exc)))

    if registros_validos:
        stmt = pg_insert(MedicionContaminante).values(registros_validos)
        upsert_stmt = stmt.on_conflict_do_update(
            constraint="uq_medicion_cont_est_fecha_tipo",
            set_={
                "valor": stmt.excluded.valor,
                "unidad": stmt.excluded.unidad,
                "origen_dato": stmt.excluded.origen_dato,
                "registrado_por": stmt.excluded.registrado_por,
            },
        )
        await db.execute(upsert_stmt)
        await db.commit()

    return ImportacionResponse(insertados=len(registros_validos), errores=errores)
