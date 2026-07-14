import sys
from typing import Any

from app.api.routes.admin_dashboard_match_summaries import (
    DASHBOARD_MATCH_SAMPLE_LIMIT,
    _match_action_summary,
    _match_geo_quality_summary,
    _recent_match_sample,
)
from app.api.routes.admin_dashboard_session_summaries import _session_missing_field_summary
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_summary_facade(match: MatchRecord) -> dict[str, Any]:
    return _admin_attr("_match_summary", lambda item: {})(match)

