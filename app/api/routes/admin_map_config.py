from fastapi import APIRouter, Request

from app.api.routes.admin_map_config_items import _map_config_item, _map_config_items
from app.api.routes.admin_map_config_request import _request_public_base_url
from app.api.routes.admin_map_config_request_details import (
    _is_local_map_config_host,
    _map_config_callback_url,
    _map_config_request_host,
)
from app.api.routes.admin_map_config_results import _map_production_config_read
from app.api.routes.admin_models import MapProductionConfigRead
from app.core.config import settings

router = APIRouter()


def _build_map_production_config(request: Request) -> MapProductionConfigRead:
    public_base_url = _request_public_base_url(request)
    host = _map_config_request_host(public_base_url, request)
    is_local_host = _is_local_map_config_host(host)
    callback_url = _map_config_callback_url(public_base_url)
    items = _map_config_items(host, is_local_host)
    return _map_production_config_read(
        items,
        public_base_url=public_base_url,
        request_host=host,
        callback_url=callback_url,
        amap_web_key_configured=bool(settings.amap_web_key),
        amap_js_key_configured=bool(settings.amap_js_key),
        amap_security_js_code_configured=bool(settings.amap_security_js_code),
    )


@router.get("/map/config", response_model=MapProductionConfigRead)
def get_map_production_config(request: Request) -> MapProductionConfigRead:
    return _build_map_production_config(request)
