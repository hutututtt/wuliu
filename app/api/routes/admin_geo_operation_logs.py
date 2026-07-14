import sys
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_geo_operation_log_payloads import (
    _geo_point_upsert_changes,
    _geo_point_upsert_summary,
    _geo_probe_changes,
    _geo_route_calculation_changes,
    _geo_route_calculation_summary,
    _geo_sync_changes,
    _geo_sync_summary,
)
from app.api.routes.admin_models import GeoPointUpsert, GeoRouteCalculate
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import GeoPoint, GeoRoute


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _geo_route_count(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(GeoRoute)) or 0)


def _log_geo_route_calculation(
    db: Session,
    payload: GeoRouteCalculate,
    route: GeoRoute,
) -> None:
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="calculate",
        entity_type="geo_route",
        entity_id=route.id,
        summary=_geo_route_calculation_summary(payload),
        changes=_geo_route_calculation_changes(payload, route),
    )


def _log_geo_point_upsert(
    db: Session,
    payload: GeoPointUpsert,
    point: GeoPoint,
    *,
    previous_route_count: int,
) -> None:
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="upsert",
        entity_type="geo_point",
        entity_id=point.id,
        summary=_geo_point_upsert_summary(point),
        changes=_geo_point_upsert_changes(
            payload,
            previous_route_count=previous_route_count,
            current_route_count=_geo_route_count(db),
        ),
    )
