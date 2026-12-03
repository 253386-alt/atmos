from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from geoalchemy2 import WKTElement
from shapely.geometry import shape
from shapely.validation import explain_validity
import json
import pandas as pd
import io
from uuid import UUID

from app.core.database import get_db
from app.models.zonas_estudio import ZonasEstudio
from app.models.puntos_geograficos import PuntosGeograficos
from app.schemas.geografia import (
    ZonaCreate, ZonaUpdate, ZonaOut,
    PuntoGeograficoCreate, PuntoGeograficoUpdate, PuntoGeograficoOut
)

router = APIRouter()

# ============================================================================
# ZONAS DE ESTUDIO
# ============================================================================

@router.get("/zonas", response_model=list[ZonaOut], tags=["zonas"])
async def listar_zonas(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(
            ZonasEstudio.id, ZonasEstudio.nombre, ZonasEstudio.descripcion,
            func.ST_AsGeoJSON(ZonasEstudio.poligono).label("poligono_geojson"),
            ZonasEstudio.area_km2, ZonasEstudio.elevacion_min_msnm,
            ZonasEstudio.elevacion_max_msnm, ZonasEstudio.creado_por,
            ZonasEstudio.creado_en, ZonasEstudio.actualizado_en,
        )
    )
    filas = result.all()
    zonas = []
    for fila in filas:
        poligono_dict = json.loads(fila.poligono_geojson) if fila.poligono_geojson else None
        zonas.append(ZonaOut(
            id=fila.id, nombre=fila.nombre, descripcion=fila.descripcion,
            poligono_geojson=poligono_dict, area_km2=fila.area_km2,
            elevacion_min_msnm=fila.elevacion_min_msnm,
            elevacion_max_msnm=fila.elevacion_max_msnm,
            creado_por=fila.creado_por, creado_en=fila.creado_en,
            actualizado_en=fila.actualizado_en,
        ))
    return zonas

@router.post("/zonas", response_model=ZonaOut, status_code=status.HTTP_201_CREATED, tags=["zonas"])
async def crear_zona(zona: ZonaCreate, db: AsyncSession = Depends(get_db)):
    try:
        geom = shape(zona.poligono_geojson)
        if not geom.is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El poligono no es geometricamente valido"
            )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"GeoJSON invalido: {str(e)}"
        )

    db_zona = ZonasEstudio(
        nombre=zona.nombre, descripcion=zona.descripcion,
        poligono=WKTElement(geom.wkt, srid=4326),
    )
    db.add(db_zona)
    await db.commit()
    await db.refresh(db_zona)

    result = await db.execute(
        select(
            ZonasEstudio.id, ZonasEstudio.nombre, ZonasEstudio.descripcion,
            func.ST_AsGeoJSON(ZonasEstudio.poligono).label("poligono_geojson"),
            ZonasEstudio.area_km2, ZonasEstudio.elevacion_min_msnm,
            ZonasEstudio.elevacion_max_msnm, ZonasEstudio.creado_por,
            ZonasEstudio.creado_en, ZonasEstudio.actualizado_en,
        ).where(ZonasEstudio.id == db_zona.id)
    )
    fila = result.first()
    poligono_dict = json.loads(fila.poligono_geojson) if fila.poligono_geojson else None
    return ZonaOut(
        id=fila.id, nombre=fila.nombre, descripcion=fila.descripcion,
        poligono_geojson=poligono_dict, area_km2=fila.area_km2,
        elevacion_min_msnm=fila.elevacion_min_msnm,
        elevacion_max_msnm=fila.elevacion_max_msnm,
        creado_por=fila.creado_por, creado_en=fila.creado_en,
        actualizado_en=fila.actualizado_en,
    )

@router.put("/zonas/{zona_id}", response_model=ZonaOut, tags=["zonas"])
async def actualizar_zona(
    zona_id: UUID, zona: ZonaUpdate, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(ZonasEstudio).where(ZonasEstudio.id == zona_id))
    db_zona = result.scalar_one_or_none()
    if not db_zona:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La zona con id {zona_id} no existe."
        )

    update_data = zona.model_dump(exclude_unset=True)
    if "poligono_geojson" in update_data:
        try:
            geom = shape(update_data["poligono_geojson"])
            if not geom.is_valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El poligono no es geometricamente valido"
                )
            update_data["poligono"] = WKTElement(geom.wkt, srid=4326)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"GeoJSON invalido: {str(e)}"
            )
        del update_data["poligono_geojson"]

    for campo, valor in update_data.items():
        setattr(db_zona, campo, valor)

    await db.commit()
    await db.refresh(db_zona)

    result = await db.execute(
        select(
            ZonasEstudio.id, ZonasEstudio.nombre, ZonasEstudio.descripcion,
            func.ST_AsGeoJSON(ZonasEstudio.poligono).label("poligono_geojson"),
            ZonasEstudio.area_km2, ZonasEstudio.elevacion_min_msnm,
            ZonasEstudio.elevacion_max_msnm, ZonasEstudio.creado_por,
            ZonasEstudio.creado_en, ZonasEstudio.actualizado_en,
        ).where(ZonasEstudio.id == zona_id)
    )
    fila = result.first()
    poligono_dict = json.loads(fila.poligono_geojson) if fila.poligono_geojson else None
    return ZonaOut(
        id=fila.id, nombre=fila.nombre, descripcion=fila.descripcion,
        poligono_geojson=poligono_dict, area_km2=fila.area_km2,
        elevacion_min_msnm=fila.elevacion_min_msnm,
        elevacion_max_msnm=fila.elevacion_max_msnm,
        creado_por=fila.creado_por, creado_en=fila.creado_en,
        actualizado_en=fila.actualizado_en,
    )

@router.delete("/zonas/{zona_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["zonas"])
async def eliminar_zona(zona_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ZonasEstudio).where(ZonasEstudio.id == zona_id))
    db_zona = result.scalar_one_or_none()
    if not db_zona:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La zona con id {zona_id} no existe."
        )
    await db.execute(delete(ZonasEstudio).where(ZonasEstudio.id == zona_id))
    await db.commit()
    return None

# ============================================================================
# PUNTOS GEOGRAFICOS
# ============================================================================

@router.get("/puntos-geograficos", response_model=list[PuntoGeograficoOut], tags=["puntos-geograficos"])
async def listar_puntos_geograficos(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PuntosGeograficos))
    return result.scalars().all()

@router.post("/puntos-geograficos", response_model=PuntoGeograficoOut, status_code=status.HTTP_201_CREATED, tags=["puntos-geograficos"])
async def crear_punto_geografico(
    punto: PuntoGeograficoCreate, db: AsyncSession = Depends(get_db)
):
    db_punto = PuntosGeograficos(
        zona_id=punto.zona_id, nombre=punto.nombre, descripcion=punto.descripcion,
        latitud=punto.latitud, longitud=punto.longitud,
        elevacion_msnm=punto.elevacion_msnm, origen_dato=punto.origen_dato,
    )
    db.add(db_punto)
    await db.commit()
    await db.refresh(db_punto)
    return db_punto

@router.patch("/puntos-geograficos/{punto_id}", response_model=PuntoGeograficoOut, tags=["puntos-geograficos"])
async def actualizar_punto_geografico(
    punto_id: UUID, punto: PuntoGeograficoUpdate, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(PuntosGeograficos).where(PuntosGeograficos.id == punto_id))
    db_punto = result.scalar_one_or_none()
    if not db_punto:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El punto geografico con id {punto_id} no existe."
        )
    update_data = punto.model_dump(exclude_unset=True)
    for campo, valor in update_data.items():
        setattr(db_punto, campo, valor)
    await db.commit()
    await db.refresh(db_punto)
    return db_punto

@router.delete("/puntos-geograficos/{punto_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["puntos-geograficos"])
async def eliminar_punto_geografico(punto_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PuntosGeograficos).where(PuntosGeograficos.id == punto_id))
    db_punto = result.scalar_one_or_none()
    if not db_punto:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El punto geografico con id {punto_id} no existe."
        )
    await db.execute(delete(PuntosGeograficos).where(PuntosGeograficos.id == punto_id))
    await db.commit()
    return None

@router.post("/puntos-geograficos/importar", tags=["puntos-geograficos"])
async def importar_puntos_geograficos(
    file: UploadFile = File(..., description="Archivo CSV, Excel o GeoJSON"),
    db: AsyncSession = Depends(get_db)
):
    filename = file.filename or ""
    contenido_archivo = await file.read()
    errores = []
    insertados = 0

    try:
        if filename.lower().endswith(".csv"):
            df = pd.read_csv(io.BytesIO(contenido_archivo))
        elif filename.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(contenido_archivo))
        elif filename.lower().endswith(".geojson"):
            data = json.loads(contenido_archivo.decode("utf-8"))
            if data.get("type") == "FeatureCollection":
                filas = []
                for feature in data.get("features", []):
                    props = feature.get("properties", {})
                    geom = feature.get("geometry", {})
                    if geom.get("type") == "Point":
                        coords = geom.get("coordinates", [])
                        if len(coords) >= 2:
                            props["longitud"] = coords[0]
                            props["latitud"] = coords[1]
                    filas.append(props)
                df = pd.DataFrame(filas)
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El GeoJSON debe ser una FeatureCollection."
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Formato no soportado. Use .csv, .xlsx, .xls o .geojson"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al leer el archivo: {str(e)}"
        )

    for idx, fila in df.iterrows():
        numero_fila = int(idx) + 2
        try:
            nombre = str(fila.get("nombre", "")).strip()
            if not nombre:
                raise ValueError("Falta el nombre del punto.")
            latitud = float(fila["latitud"])
            longitud = float(fila["longitud"])
            elevacion = float(fila.get("elevacion_msnm", 0))
            if not -90 <= latitud <= 90:
                raise ValueError(f"Latitud {latitud} fuera de rango [-90, 90].")
            if not -180 <= longitud <= 180:
                raise ValueError(f"Longitud {longitud} fuera de rango [-180, 180].")
            if not -500 <= elevacion <= 9000:
                raise ValueError(f"Elevacion {elevacion} fuera de rango [-500, 9000].")
            zona_id_raw = fila.get("zona_id", None)
            zona_id = UUID(str(zona_id_raw)) if pd.notna(zona_id_raw) and str(zona_id_raw).strip() else None
            origen_dato = str(fila.get("origen_dato", "manual")).strip()
            if origen_dato not in ("manual", "csv", "excel", "geojson"):
                origen_dato = "csv" if filename.lower().endswith(".csv") else "excel"
            db_punto = PuntosGeograficos(
                zona_id=zona_id, nombre=nombre,
                descripcion=str(fila.get("descripcion", "")) if pd.notna(fila.get("descripcion")) else None,
                latitud=latitud, longitud=longitud, elevacion_msnm=elevacion,
                origen_dato=origen_dato,
            )
            db.add(db_punto)
            insertados += 1
        except Exception as e:
            errores.append({"fila": numero_fila, "motivo": str(e)})

    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_BAD_REQUEST,
            detail=f"Error al guardar en base de datos: {str(e)}"
        )

    return {
        "insertados": insertados,
        "errores": errores
    }
