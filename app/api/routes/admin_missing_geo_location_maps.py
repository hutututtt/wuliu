from typing import Any, Callable

from app.models import MatchRecord


def _record_missing_geo_location(
    location_map: dict[str, dict[str, Any]],
    *,
    match: MatchRecord,
    location: object,
) -> None:
    key = str(location or "").strip()
    if not key:
        return
    item = location_map.setdefault(
        key,
        {
            "location": key,
            "count": 0,
            "match_ids": set(),
            "latest_match_id": match.id,
            "latest_match_reason": match.reason,
        },
    )
    item["count"] += 1
    item["match_ids"].add(match.id)


def _missing_geo_location_map(
    matches: list[MatchRecord],
    *,
    match_summary: Callable[[MatchRecord], dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    location_map: dict[str, dict[str, Any]] = {}
    for match in matches:
        summary = match_summary(match)
        if summary.get("geo_quality") != "low":
            continue
        for location in summary.get("missing_geo_locations") or []:
            _record_missing_geo_location(location_map, match=match, location=location)
    return location_map
