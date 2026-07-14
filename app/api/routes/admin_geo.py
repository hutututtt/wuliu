from fastapi import APIRouter

from app.api.routes import (
    admin_geo_probe,
    admin_geo_resources,
    admin_geo_status,
    admin_map_config,
    admin_matching_strategy,
)
from app.api.routes.admin_geo_probe import probe_geo_provider
from app.api.routes.admin_geo_resources import (
    calculate_geo_route,
    list_geo_points,
    list_geo_routes,
    upsert_geo_point,
)
from app.api.routes.admin_geo_resource_reads import (
    _geo_point_items,
    _geo_route_items,
)
from app.api.routes.admin_geo_location_reads import _geo_point_payload
from app.api.routes.admin_geo_status import (
    _business_locations,
    _geo_status_payload,
    _geo_status_snapshot,
    _offline_point_for_normalized,
    _sync_geo_locations,
    get_geo_status,
    sync_geo_points,
)
from app.api.routes.admin_map_config import (
    _build_map_production_config,
    _map_config_item,
    _request_public_base_url,
    get_map_production_config,
)
from app.api.routes.admin_matching_strategy import (
    _map_provider_plan,
    get_matching_strategy,
)

router = APIRouter()
router.include_router(admin_map_config.router)
router.include_router(admin_matching_strategy.router)
router.include_router(admin_geo_probe.router)
router.include_router(admin_geo_resources.router)
router.include_router(admin_geo_status.router)
