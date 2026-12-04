"""Pruebas unitarias para conversión de unidades, cardinalidad de viento, seguridad y rangos."""

from decimal import Decimal
import uuid

import pytest

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models.umbral import UmbralConfiguracion
from app.services.ingesta_service import (
    grados_a_cardinal,
    normalizar_concentracion,
    validar_rango_umbral,
)


def test_normalizar_concentracion_ppm_a_ugm3_no2() -> None:
    """1 ppm de NO2 a 25 C y 1 atm equivale a (46.01 / 24.45) * 1000 = 1881.799591 ug/m3."""
    res = normalizar_concentracion("NO2", Decimal("1"), "ppm", "ug/m3")
    assert res == Decimal("1881.799591")


def test_normalizar_concentracion_ugm3_a_ppm_co() -> None:
    """1145.55 ug/m3 de CO equivale aproximadamente a 0.999953 ppm."""
    res = normalizar_concentracion("CO", Decimal("1145.55"), "ug/m3", "ppm")
    assert res == Decimal("0.999953")


def test_particulado_rechaza_ppm() -> None:
    """PM2.5 y PM10 no permiten ppm."""
    with pytest.raises(ValueError, match="ug/m3"):
        normalizar_concentracion("PM2.5", Decimal("25"), "ppm", "ug/m3")


def test_grados_a_cardinal() -> None:
    """Verifica el mapeo de grados sexagesimales a puntos cardinales."""
    assert grados_a_cardinal(0) == "N"
    assert grados_a_cardinal(360) == "N"
    assert grados_a_cardinal(45) == "NE"
    assert grados_a_cardinal(90) == "E"
    assert grados_a_cardinal(180) == "S"
    assert grados_a_cardinal(225) == "SO"
    assert grados_a_cardinal(270) == "O"
    assert grados_a_cardinal(315) == "NO"
    assert grados_a_cardinal(None) is None


def test_validar_rango_umbral_fuera_de_rango() -> None:
    """Valores fuera de [rango_min_valido, rango_max_valido] lanzan ValueError."""
    umbral = UmbralConfiguracion(
        contaminante="PM2.5",
        unidad="ug/m3",
        rango_min_valido=Decimal("0"),
        rango_max_valido=Decimal("1000"),
        nivel_moderado=Decimal("12"),
        nivel_alto=Decimal("35.5"),
        nivel_critico=Decimal("55.5"),
    )
    assert validar_rango_umbral("PM2.5", Decimal("22.5"), "ug/m3", umbral) == Decimal("22.500000")
    with pytest.raises(ValueError, match="fuera del rango"):
        validar_rango_umbral("PM2.5", Decimal("1500"), "ug/m3", umbral)


def test_bcrypt_y_jwt_roundtrip() -> None:
    """El hash bcrypt y los tokens JWT deben validarse correctamente."""
    hashed = hash_password("SecretaAtmos2026!")
    assert verify_password("SecretaAtmos2026!", hashed)
    assert not verify_password("Incorrecta", hashed)

    uid = uuid.uuid4()
    token = create_access_token(uid, "tecnico_ambiental")
    payload = decode_access_token(token)
    assert payload["sub"] == str(uid)
    assert payload["rol"] == "tecnico_ambiental"
