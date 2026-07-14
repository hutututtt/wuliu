from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_analytics_helpers import _admin_attr
from app.api.routes.admin_dashboard_match_samples import (
    DASHBOARD_MATCH_SAMPLE_LIMIT,
    _recent_match_sample,
)
from app.models import MatchRecord


def _match_summary_facade(match: MatchRecord) -> dict[str, Any]:
    return _admin_attr("_match_summary", lambda item: {})(match)


def _match_geo_quality_summary(
    db: Session,
    matches: list[MatchRecord] | None = None,
) -> dict[str, int]:
    summary = {"high": 0, "medium": 0, "low": 0}
    if matches is None:
        matches = _recent_match_sample(db, ["recommended", "confirmed"])
    for match in matches:
        quality = str(_match_summary_facade(match).get("geo_quality") or "low")
        if quality in summary:
            summary[quality] += 1
    summary["total"] = sum(summary.values())
    return summary


def _match_action_summary(
    db: Session,
    matches: list[MatchRecord] | None = None,
) -> list[dict[str, object]]:
    counts: dict[str, dict[str, object]] = {}
    if matches is None:
        matches = _recent_match_sample(db, ["recommended", "confirmed"])
    for match in matches:
        action = _match_summary_facade(match).get("action") or {}
        key = str(action.get("key") or "candidate")
        label = str(action.get("label") or "候选可看")
        tone = str(action.get("tone") or "neutral")
        detail = str(action.get("detail") or "")
        item = counts.setdefault(
            key,
            {
                "key": key,
                "label": label,
                "tone": tone,
                "detail": detail,
                "count": 0,
            },
        )
        item["count"] = int(item["count"]) + 1
    return sorted(
        counts.values(),
        key=lambda item: (-int(item["count"]), str(item["label"])),
    )
