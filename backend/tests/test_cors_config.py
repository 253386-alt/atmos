"""Pruebas de configuración CORS para el despliegue en Vercel."""

from app.core.config import Settings


def test_cors_origin_regex_vacia_es_none() -> None:
    """Una regex vacía o con espacios debe desactivar el filtro por patrón."""
    ajustes = Settings(
        CORS_ORIGINS="https://atmosmap.vercel.app",
        CORS_ORIGIN_REGEX="   ",
    )
    assert ajustes.cors_origins_list == ["https://atmosmap.vercel.app"]
    assert ajustes.cors_origin_regex is None


def test_cors_origin_regex_se_conserva() -> None:
    """La regex de previews de Vercel debe llegar intacta al middleware."""
    patron = r"^https://atmosmap-[a-z0-9-]+\.vercel\.app$"
    ajustes = Settings(
        CORS_ORIGINS="https://atmosmap.vercel.app",
        CORS_ORIGIN_REGEX=patron,
    )
    assert ajustes.cors_origin_regex == patron
