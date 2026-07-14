import sys
from typing import Any

from app.api.routes.admin_match_action_advice import _match_action_advice
from app.api.routes.admin_match_completeness import _match_business_completeness
from app.api.routes.admin_match_dispatch_advice import _match_dispatch_advice
from app.api.routes.admin_match_summary_parts import (
    _match_geo_quality,
    _match_summary_labels,
    _match_summary_sources,
)
from app.api.routes.admin_match_summary_payloads import _match_summary_payload
from app.models import MatchRecord


def admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_summary(match: MatchRecord) -> dict[str, Any]:
    details = match.details or {}
    pickup = details.get("pickup") or {}
    destination = details.get("destination") or {}
    route_alignment = details.get("route_alignment") or {}
    detour = details.get("detour") or {}
    time_window = details.get("time") or {}
    business_completeness = admin_attr(
        "_match_business_completeness", _match_business_completeness
    )(match)

    labels = _match_summary_labels(
        pickup,
        destination,
        route_alignment,
        detour,
        time_window,
    )
    distance_sources, coordinate_sources = _match_summary_sources(
        pickup,
        destination,
        route_alignment,
    )
    geo_quality, geo_quality_label, geo_review_note, missing_locations = _match_geo_quality(
        pickup,
        destination,
        route_alignment,
        detour,
    )
    action = admin_attr("_match_action_advice", _match_action_advice)(match, geo_quality)
    dispatch_advice = admin_attr("_match_dispatch_advice", _match_dispatch_advice)(
        match,
        action,
        geo_quality,
        pickup,
        destination,
        route_alignment,
        detour,
        time_window,
        business_completeness,
    )
    return _match_summary_payload(
        match,
        labels=labels,
        pickup=pickup,
        destination=destination,
        route_alignment=route_alignment,
        detour=detour,
        time_window=time_window,
        distance_sources=distance_sources,
        coordinate_sources=coordinate_sources,
        geo_quality=geo_quality,
        geo_quality_label=geo_quality_label,
        geo_review_note=geo_review_note,
        missing_locations=missing_locations,
        business_completeness=business_completeness,
        action=action,
        dispatch_advice=dispatch_advice,
    )
