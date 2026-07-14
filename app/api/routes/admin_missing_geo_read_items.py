from typing import Any

from app.api.routes.admin_models import MissingGeoLocationRead


def _missing_geo_location_read(item: dict[str, Any], point: Any) -> MissingGeoLocationRead:
    match_ids = sorted(item["match_ids"], reverse=True)
    return MissingGeoLocationRead(
        location=item["location"],
        count=item["count"],
        match_count=len(item["match_ids"]),
        match_ids=match_ids[:20],
        resolved=point is not None,
        source=point.source if point else None,
        longitude=round(float(point.longitude), 6) if point else None,
        latitude=round(float(point.latitude), 6) if point else None,
        latest_match_id=item["latest_match_id"],
        latest_match_reason=item["latest_match_reason"],
    )


def _sorted_missing_geo_location_reads(
    reads: list[MissingGeoLocationRead],
    *,
    limit: int,
) -> list[MissingGeoLocationRead]:
    return sorted(
        reads,
        key=lambda item: (
            item.resolved,
            -item.match_count,
            -item.count,
            item.location,
        ),
    )[:limit]
