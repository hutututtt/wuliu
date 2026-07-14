import sys
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_geo_operation_logs import _geo_probe_changes
from app.api.routes.admin_geo_probe_results import (
    _geo_probe_message,
    _geo_probe_read,
    _geo_probe_summary,
)
from app.api.routes.admin_models import GeoProbeRead, GeoProbeRequest
from app.api.routes.admin_utils import log_operation as _log_operation
from app.core.config import settings
from app.db.session import get_db
from app.models import GeoRoute
from app.services.geo_service import GeoService

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.post("/geo/probe", response_model=GeoProbeRead)
def probe_geo_provider(
    payload: GeoProbeRequest, db: Session = Depends(get_db)
) -> GeoProbeRead:
    geo = _admin_attr("GeoService", GeoService)(db)
    origin_query = payload.origin.strip()
    destination_query = payload.destination.strip()
    metrics = geo.route_metrics(origin_query, destination_query)
    origin_point = geo.geocode(origin_query, allow_remote=False)
    destination_point = geo.geocode(destination_query, allow_remote=False)
    route_cached = bool(
        db.scalar(
            select(GeoRoute)
            .where(
                GeoRoute.route_key
                == GeoService._route_key(
                    geo.normalize(origin_query),
                    geo.normalize(destination_query),
                )
            )
            .limit(1)
        )
    )
    ready = bool(metrics and origin_point and destination_point)
    amap_configured = bool(settings.amap_web_key)
    message = _geo_probe_message(
        ready=ready,
        distance_source=str(metrics.get("distance_source") or "") if metrics else "",
        amap_configured=amap_configured,
    )

    result = _geo_probe_read(
        amap_configured=amap_configured,
        origin=origin_query,
        destination=destination_query,
        origin_point=origin_point,
        destination_point=destination_point,
        metrics=metrics,
        route_cached=route_cached,
        ready_for_matching=ready,
        message=message,
        geo_point_payload=_admin_attr("_geo_point_payload", lambda _point: None),
    )
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="probe",
        entity_type="geo_route",
        entity_id=None,
        summary=_geo_probe_summary(origin=origin_query, destination=destination_query),
        changes=_geo_probe_changes(
            origin=origin_query,
            destination=destination_query,
            provider=result.provider,
            distance_source=result.distance_source,
            ready_for_matching=result.ready_for_matching,
        ),
    )
    db.commit()
    return result
