from datetime import UTC, datetime

from app.api.routes.admin_models import MapConfigCheckItem, MapProductionConfigRead


def _map_config_counts(items: list[MapConfigCheckItem]) -> tuple[int, int, int]:
    ready_count = sum(1 for item in items if item.status == "ready")
    warning_count = sum(1 for item in items if item.status == "warning")
    missing_count = sum(1 for item in items if item.status == "missing")
    return ready_count, warning_count, missing_count


def _map_config_status(*, warning_count: int, missing_count: int) -> str:
    return "missing" if missing_count else "warning" if warning_count else "ready"


def _map_production_config_read(
    items: list[MapConfigCheckItem],
    *,
    public_base_url: str,
    request_host: str,
    callback_url: str,
    amap_web_key_configured: bool,
    amap_js_key_configured: bool,
    amap_security_js_code_configured: bool,
) -> MapProductionConfigRead:
    ready_count, warning_count, missing_count = _map_config_counts(items)
    return MapProductionConfigRead(
        generated_at=datetime.now(UTC),
        status=_map_config_status(
            warning_count=warning_count,
            missing_count=missing_count,
        ),
        ready_count=ready_count,
        warning_count=warning_count,
        missing_count=missing_count,
        public_base_url=public_base_url,
        request_host=request_host,
        callback_url=callback_url,
        amap_web_key_configured=amap_web_key_configured,
        amap_js_key_configured=amap_js_key_configured,
        amap_security_js_code_configured=amap_security_js_code_configured,
        js_domain_hint=request_host,
        items=items,
    )
