import sys
from typing import Any

from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _presenter_attr(name: str, default: Any) -> Any:
    presenter_module = sys.modules.get("app.api.routes.admin_match_presenters")
    return getattr(presenter_module, name, default) if presenter_module is not None else default


def _match_summary_for_filter(match: MatchRecord) -> dict[str, Any]:
    match_summary = _admin_attr("_match_summary", None)
    if match_summary is None:
        match_summary = _presenter_attr("_match_summary", None)
    if match_summary is None:
        from app.api.routes.admin_match_presenters import _match_summary as match_summary
    return match_summary(match)


def _filter_matches_by_geo_quality(
    matches: list[MatchRecord], geo_quality: str | None
) -> list[MatchRecord]:
    if not geo_quality:
        return matches
    return [
        item
        for item in matches
        if _match_summary_for_filter(item).get("geo_quality") == geo_quality
    ]


def _filter_matches_by_time_status(
    matches: list[MatchRecord], time_status: str | None
) -> list[MatchRecord]:
    if not isinstance(time_status, str):
        return matches
    if not time_status:
        return matches
    return [
        item
        for item in matches
        if _match_summary_for_filter(item).get("time_verdict") == time_status
    ]


def _filter_matches_by_action(
    matches: list[MatchRecord], action: str | None
) -> list[MatchRecord]:
    if not action:
        return matches
    return [
        item
        for item in matches
        if ((_match_summary_for_filter(item).get("action") or {}).get("key")) == action
    ]
