from app.core.config import settings


def _same_amap_key_configured() -> bool:
    return bool(
        settings.amap_web_key
        and settings.amap_js_key
        and settings.amap_web_key == settings.amap_js_key
    )
