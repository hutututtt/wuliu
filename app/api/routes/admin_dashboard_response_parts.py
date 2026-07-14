from app.api.routes.admin_dashboard_activity import (
    _dashboard_recent_activity,
    _dashboard_since,
)
from app.api.routes.admin_dashboard_counts import (
    _dashboard_business,
    _dashboard_last_24h,
    _dashboard_status,
    _dashboard_totals,
)
from app.api.routes.admin_dashboard_followups import _dashboard_follow_ups
from app.api.routes.admin_dashboard_strategy import _dashboard_matching_strategy_snapshot


def _dashboard_response(
    *,
    totals: dict,
    last_24h: dict,
    status: dict,
    business: dict,
    notice_queue: dict,
    analytics: dict,
    match_geo_quality: list[dict],
    match_action_summary: list[dict],
    session_missing_fields: list[dict],
    matching_strategy_snapshot: dict,
    follow_ups: list,
    recent: dict,
) -> dict:
    return {
        "totals": totals,
        "last_24h": last_24h,
        "status": status,
        "business": business,
        "notice_queue": notice_queue,
        "analytics": analytics,
        "match_geo_quality": match_geo_quality,
        "match_action_summary": match_action_summary,
        "session_missing_fields": session_missing_fields,
        "matching_strategy_snapshot": matching_strategy_snapshot,
        "follow_ups": follow_ups,
        "recent": recent,
    }
