"""Endpoints CRUD de zonas de estudio y puntos geográficos (RF-01)."""

import io
import json
from typing import Optional
from uuid import UUID

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from geoalchemy2 import WKTElement
from shapely.geometry import shape
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.geografia import PuntoGeografico, ZonaEstudio
from app.models.usuario import Usuario
from app.schemas.geografia import (
    PuntoGeograficoCreate,
    PuntoGeograficoOut,
    PuntoGeograficoUpdate,
    ZonaCreate,
    ZonaOut,
    ZonaUpdate,
)

router = APIRouter(tags=["Geografía"])


async def _fetch_zona_out(zona_id: UUID, db: AsyncSession) -> ZonaOut:
    result = await db.execute(
        select(
            ZonaEstudio.id,
            ZonaEstudio.nombre,
            ZonaEstudio.descripcion,
            func.ST_AsGeoJSON(ZonaEstudio.poligono).label("poligono_geojson"),
            ZonaEstudio.area_km2,
            ZonaEstudio.elevacion_min_msnm,
            ZonaEstudio.elevacion_max_msnm,
            ZonaEstudio.creado_por,
            ZonaEstudio.creado_en,
            ZonaEstudio.actualizado_en,
        ).where(ZonaEstudio.id == zona_id)
    )
    fila = result.first()
    if fila is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La zona con id {zona_id} no existe.",
        )
    return ZonaOut(
        id=fila.id,
        nombre=fila.nombre,
        descripcion=fila.descripcion,
        poligono_geojson=json.loads(fila.poligono_geojson) if fila.poligono_geojson else None,
        area_km2=float(fila.area_km2) if fila.area_km2 is not None else None,
        elevacion_min_msnm=(
            float(fila.elevacion_min_msnm) if fila.elevacion_min_msnm is not None else None
        ),
        elevacion_max_msnm=(
            float(fila.elevacion_max_msnm) if fila.elevacion_max_msnm is not None else None
        ),
        creado_por=fila.creado_por,
        creado_en=fila.creado_en,
        actualizado_en=fila.actualizado_en,
    )


def _validar_poligono(geojson_dict: dict) -> WKTElement:
    try:
        geom = shape(geojson_dict)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"GeoJSON inválido: {exc}",
        ) from exc
    if geom.geom_type != "Polygon":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La geometría debe ser de tipo Polygon.",
        )
    if not geom.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El polígono no es geométricamente válido.",
        )
    return WKTElement(geom.wkt, srid=4326)


@router.get("/zonas", response_model=list[ZonaOut])
async def listar_zonas(
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ZonaOut]:
    """Lista todas las zonas de estudio con su polígono GeoJSON y área en km²."""
    result = await db.execute(
        select(
            ZonaEstudio.id,
            ZonaEstudio.nombre,
            ZonaEstudio.descripcion,
            func.ST_AsGeoJSON(ZonaEstudio.poligono).label("poligono_geojson"),
            ZonaEstudio.area_km2,
            ZonaEstudio.elevacion_min_msnm,
            ZonaEstudio.elevacion_max_msnm,
            ZonaEstudio.creado_por,
            ZonaEstudio.creado_en,
            ZonaEstudio.actualizado_en,
        ).order_by(ZonaEstudio.creado_en.desc())
    )
    zonas: list[ZonaOut] = []
    for fila in result.all():
        zonas.append(
            ZonaOut(
                id=fila.id,
                nombre=fila.nombre,
                descripcion=fila.descripcion,
                poligono_geojson=(
                    json.loads(fila.poligono_geojson) if fila.poligono_geojson else None
                ),
                area_km2=float(fila.area_km2) if fila.area_km2 is not None else None,
                elevacion_min_msnm=(
                    float(fila.elevacion_min_msnm)
                    if fila.elevacion_min_msnm is not None
                    else None
                ),
                elevacion_max_msnm=(
                    float(fila.elevacion_max_msnm)
                    if fila.elevacion_max_msnm is not None
                    else None
                ),
                creado_por=fila.creado_por,
                creado_en=fila.creado_en,
                actualizado_en=fila.actualizado_en,
            )
        )
    return zonas


@router.post("/zonas", response_model=ZonaOut, status_code=status.HTTP_201_CREATED)
async def crear_zona(
    zona: ZonaCreate,
    current_user: Usuario = Depends(
        require_roles("administrador", "analista_ambiental")
    ),
    db: AsyncSession = Depends(get_db),
) -> ZonaOut:
    """Crea una zona de estudio validando geometría Polygon en SRID 4326."""
    poligono_wkt = _validar_poligono(zona.poligono_geojson)
    db_zona = ZonaEstudio(
        nombre=zona.nombre.strip(),
        descripcion=zona.descripcion,
        poligono=poligono_wkt,
        creado_por=current_user.id,
    )
    db.add(db_zona)
    await db.commit()
    await db.refresh(db_zona)
    return await _fetch_zona_out(db_zona.id, db)


@router.put("/zonas/{zona_id}", response_model=ZonaOut)
async def actualizar_zona(
    zona_id: UUID,
    zona: ZonaUpdate,
    _: Usuario = Depends(require_roles("administrador", "analista_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> ZonaOut:
    """Actualiza nombre, descripción o polígono de una zona de estudio."""
    result = await db.execute(select(ZonaEstudio).where(ZonaEstudio.id == zona_id))
    db_zona = result.scalar_one_or_none()
    if db_zona is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La zona con id {zona_id} no existe.",
        )

    update_data = zona.model_dump(exclude_unset=True)
    if "poligono_geojson" in update_data:
        db_zona.poligono = _validar_poligono(update_data.pop("poligono_geojson"))
    for campo, valor in update_data.items():
        setattr(db_zona, campo, valor.strip() if isinstance(valor, str) else valor)

    await db.commit()
    return await _fetch_zona_out(zona_id, db)


@router.delete("/zonas/{zona_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_zona(
    zona_id: UUID,
    _: Usuario = Depends(require_roles("administrador", "analista_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Elimina una zona de estudio."""
    result = await db.execute(select(ZonaEstudio.id).where(ZonaEstudio.id == zona_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La zona con id {zona_id} no existe.",
        )
    await db.execute(delete(ZonaEstudio).where(ZonaEstudio.id == zona_id))
    await db.commit()


@router.get("/puntos-geograficos", response_model=list[PuntoGeograficoOut])
async def listar_puntos_geograficos(
    zona_id: Optional[UUID] = Query(default=None),
    _: Usuario = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PuntoGeograficoOut]:
    """Lista puntos geográficos de estudio registrados."""
    stmt = select(PuntoGeografico).order_by(PuntoGeografico.creado_en.desc())
    if zona_id is not None:
        stmt = stmt.where(PuntoGeografico.zona_id == zona_id)
    result = await db.execute(stmt)
    return [PuntoGeograficoOut.model_validate(p) for p in result.scalars().all()]


@router.post(
    "/puntos-geograficos",
    response_model=PuntoGeograficoOut,
    status_code=status.HTTP_201_CREATED,
)
async def crear_punto_geografico(
    punto: PuntoGeograficoCreate,
    current_user: Usuario = Depends(
        require_roles("administrador", "analista_ambiental", "tecnico_ambiental")
    ),
    db: AsyncSession = Depends(get_db),
) -> PuntoGeograficoOut:
    """Registra un punto geográfico con latitud, longitud y elevación m.s.n.m."""
    db_punto = PuntoGeografico(
        zona_id=punto.zona_id,
        nombre=punto.nombre.strip(),
        descripcion=punto.descripcion,
        latitud=punto.latitud,
        longitud=punto.longitud,
        elevacion_msnm=punto.elevacion_msnm,
        origen_dato=punto.origen_dato,
        creado_por=current_user.id,
    )
    db.add(db_punto)
    await db.commit()
    await db.refresh(db_punto)
    return PuntoGeograficoOut.model_validate(db_punto)


@router.patch("/puntos-geograficos/{punto_id}", response_model=PuntoGeograficoOut)
async def actualizar_punto_geografico(
    punto_id: UUID,
    punto: PuntoGeograficoUpdate,
    _: Usuario = Depends(require_roles("administrador", "analista_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> PuntoGeograficoOut:
    """Actualiza un punto geográfico existente."""
    result = await db.execute(
        select(PuntoGeografico).where(PuntoGeografico.id == punto_id)
    )
    db_punto = result.scalar_one_or_none()
    if db_punto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El punto geográfico con id {punto_id} no existe.",
        )
    for campo, valor in punto.model_dump(exclude_unset=True).items():
        setattr(db_punto, campo, valor)
    await db.commit()
    await db.refresh(db_punto)
    return PuntoGeograficoOut.model_validate(db_punto)


@router.delete("/puntos-geograficos/{punto_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_punto_geografico(
    punto_id: UUID,
    _: Usuario = Depends(require_roles("administrador", "analista_ambiental")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Elimina un punto geográfico."""
    result = await db.execute(
        select(PuntoGeografico.id).where(PuntoGeografico.id == punto_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El punto geográfico con id {punto_id} no existe.",
        )
    await db.execute(delete(PuntoGeografico).where(PuntoGeografico.id == punto_id))
    await db.commit()


@router.post("/puntos-geograficos/importar")
async def importar_puntos_geograficos(
    file: UploadFile = File(..., description="Archivo CSV, Excel o GeoJSON"),
    current_user: Usuario = Depends(
        require_roles("administrador", "analista_ambiental", "tecnico_ambiental")
    ),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Importa puntos geográficos desde CSV, Excel o GeoJSON FeatureCollection."""
    filename = file.filename or ""
    contenido_archivo = await file.read()
    errores: list[dict] = []
    insertados = 0

    try:
        lower = filename.lower()
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(contenido_archivo))
            origen_default = "csv"
        elif lower.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(contenido_archivo))
            origen_default = "excel"
        elif lower.endswith(".geojson"):
            data = json.loads(contenido_archivo.decode("utf-8"))
            if data.get("type") != "FeatureCollection":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El GeoJSON debe ser una FeatureCollection.",
                )
            filas = []
            for feature in data.get("features", []):
                props = dict(feature.get("properties") or {})
                geom = feature.get("geometry") or {}
                if geom.get("type") == "Point":
                    coords = geom.get("coordinates", [])
                    if len(coords) >= 2:
                        props["longitud"] = coords[0]
                        props["latitud"] = coords[1]
                    if len(coords) >= 3 and "elevacion_msnm" not in props:
                        props["elevacion_msnm"] = coords[2]
                filas.append(props)
            df = pd.DataFrame(filas)
            origen_default = "geojson"
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Formato no soportado. Use .csv, .xlsx, .xls o .geojson",
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al leer el archivo: {exc}",
        ) from exc

    for idx, fila in df.iterrows():
        numero_fila = int(idx) + 2
        try:
            nombre = str(fila.get("nombre", "")).strip()
            if not nombre or nombre.lower() == "nan":
                raise ValueError("Falta el nombre del punto.")
            latitud = float(fila["latitud"])
            longitud = float(fila["longitud"])
            elevacion = float(fila.get("elevacion_msnm", 0))
            if not -90 <= latitud <= 90:
                raise ValueError(f"Latitud {latitud} fuera de rango [-90, 90].")
            if not -180 <= longitud <= 180:
                raise ValueError(f"Longitud {longitud} fuera de rango [-180, 180].")
            if not -500 <= elevacion <= 9000:
                raise ValueError(f"Elevación {elevacion} fuera de rango [-500, 9000].")

            zona_id_raw = fila.get("zona_id", None)
            zona_id = (
                UUID(str(zona_id_raw))
                if pd.notna(zona_id_raw) and str(zona_id_raw).strip()
                else None
            )
            desc_raw = fila.get("descripcion")
            db_punto = PuntoGeografico(
                zona_id=zona_id,
                nombre=nombre,
                descripcion=str(desc_raw) if pd.notna(desc_raw) else None,
                latitud=latitud,
                longitud=longitud,
                elevacion_msnm=elevacion,
                origen_dato=origen_default,
                creado_por=current_user.id,
            )
            db.add(db_punto)
            insertados += 1
        except Exception as exc:
            errores.append({"fila": numero_fila, "motivo": str(exc)})

    if insertados:
        try:
            await db.commit()
        except Exception as exc:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Error al guardar en base de datos: {exc}",
            ) from exc

    return {"insertados": insertados, "errores": errores}
