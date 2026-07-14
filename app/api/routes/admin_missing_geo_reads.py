import sys
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_missing_geo_location_maps import _missing_geo_location_map
from app.api.routes.admin_missing_geo_read_items import (
    _missing_geo_location_read,
    _sorted_missing_geo_location_reads,
)
from app.api.routes.admin_models import MissingGeoLocationRead
from app.models import MatchRecord
from app.services.geo_service import GeoService


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_summary_facade(match: MatchRecord) -> dict[str, Any]:
    return _admin_attr("_match_summary", lambda item: {})(match)


def _missing_match_geo_locations(
    db: Session, limit: int = 100
) -> list[MissingGeoLocationRead]:
    geo = GeoService(db)
    matches = db.scalars(
        select(MatchRecord)
        .where(MatchRecord.status.in_(["recommended", "confirmed", "completed"]))
        .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
    ).all()
    location_map = _missing_geo_location_map(
        list(matches),
        match_summary=_match_summary_facade,
    )

    reads: list[MissingGeoLocationRead] = []
    for item in location_map.values():
        point = geo.geocode(item["location"], allow_remote=False)
        if point and point.source == "offline":
            continue
        reads.append(_missing_geo_location_read(item, point))
    return _sorted_missing_geo_location_reads(reads, limit=limit)
