import sys
from typing import Any

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _active_match_readable(match: MatchRecord) -> bool:
    return bool(
        match.cargo is not None
        and match.vehicle is not None
        and match.cargo.status in ACTIVE_CARGO_STATUSES
        and (
            match.status == "confirmed"
            or match.vehicle.status == "available"
        )
    )


def _filter_match_candidates(
    candidates: list[MatchRecord],
    *,
    notice: str | None,
    risk: str | None,
    geo_quality: str | None,
    time_status: str | None,
    action: str | None,
) -> list[MatchRecord]:
    if notice:
        match_notice_state_loaded = _admin_attr(
            "_match_notice_state_loaded", lambda item: None
        )
        candidates = [
            item for item in candidates if match_notice_state_loaded(item) == notice
        ]
    if risk:
        match_risk_state = _admin_attr("_match_risk_state", lambda item: None)
        candidates = [item for item in candidates if match_risk_state(item) == risk]
    candidates = _admin_attr("_filter_matches_by_geo_quality", lambda items, _value: items)(
        candidates, geo_quality
    )
    candidates = _admin_attr("_filter_matches_by_time_status", lambda items, _value: items)(
        candidates, time_status
    )
    candidates = _admin_attr("_filter_matches_by_action", lambda items, _value: items)(
        candidates, action
    )
    return candidates
