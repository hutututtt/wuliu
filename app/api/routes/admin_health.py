from fastapi import APIRouter

from app.api.routes import admin_alerts, admin_project_health
from app.api.routes.admin_alerts import _alert_item, _alert_items, _build_alerts, get_alerts
from app.api.routes.admin_health_facades import (
    _admin_attr,
    _build_runtime_health_facade,
    _get_geo_status_facade,
    _notice_queue_summary_facade,
    _settings,
)
from app.api.routes.admin_project_health import (
    _build_project_health,
    _project_health_item,
    get_project_health,
)

router = APIRouter()
router.include_router(admin_project_health.router)
router.include_router(admin_alerts.router)
