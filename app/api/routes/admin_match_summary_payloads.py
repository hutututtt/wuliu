from typing import Any

from app.models import MatchRecord


def _match_summary_payload(
    match: MatchRecord,
    *,
    labels: list[str],
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
    time_window: dict[str, Any],
    distance_sources: list[str],
    coordinate_sources: list[str],
    geo_quality: str,
    geo_quality_label: str,
    geo_review_note: str | None,
    missing_locations: list[str],
    business_completeness: dict[str, Any],
    action: dict[str, Any],
    dispatch_advice: dict[str, Any],
) -> dict[str, Any]:
    return {
        "text": "；".join(labels) or (match.reason or "信息不足，需人工确认"),
        "pickup_distance_km": pickup.get("distance_km"),
        "pickup_verdict": pickup.get("verdict"),
        "destination_distance_km": destination.get("distance_km"),
        "destination_off_route_km": destination.get("route_off_km"),
        "destination_verdict": destination.get("verdict"),
        "bearing_delta_degree": route_alignment.get("bearing_delta_degree"),
        "route_alignment_verdict": route_alignment.get("verdict"),
        "detour_km": detour.get("detour_km"),
        "detour_ratio": detour.get("detour_ratio"),
        "detour_verdict": detour.get("verdict"),
        "time_delta_hours": time_window.get("delta_hours"),
        "time_verdict": time_window.get("verdict"),
        "distance_sources": distance_sources,
        "coordinate_sources": coordinate_sources,
        "geo_quality": geo_quality,
        "geo_quality_label": geo_quality_label,
        "geo_review_note": geo_review_note,
        "missing_geo_locations": missing_locations,
        "business_completeness": business_completeness,
        "action": action,
        "dispatch_advice": dispatch_advice,
    }
