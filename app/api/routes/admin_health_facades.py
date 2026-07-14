import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_geo import _geo_status_snapshot
from app.api.routes.admin_runtime_health import _build_runtime_health
from app.core.config import settings


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _settings():
    return _admin_attr("settings", settings)


def _notice_queue_summary_facade(db: Session) -> dict[str, Any]:
    return _admin_attr("_notice_queue_summary", lambda session: {})(db)


def _build_runtime_health_facade(db: Session):
    return _admin_attr("_build_runtime_health", _build_runtime_health)(db)


def _get_geo_status_facade(db: Session) -> dict:
    return _admin_attr("_geo_status_snapshot", _geo_status_snapshot)(db)
