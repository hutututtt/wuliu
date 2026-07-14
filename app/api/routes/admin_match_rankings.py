from app.api.routes.admin_constants import MATCH_ACTION_PRIORITIES
from app.api.routes.admin_match_filter_summary import _match_summary_for_filter
from app.models import MatchRecord


def _match_status_rank(status: str | None) -> int:
    return {
        "recommended": 0,
        "confirmed": 1,
        "completed": 2,
        "rejected": 3,
        "superseded": 4,
    }.get(status or "", 9)


def _match_action_rank(match: MatchRecord) -> int:
    action = _match_summary_for_filter(match).get("action") or {}
    priority = action.get("priority")
    if priority is not None:
        return int(priority)
    key = action.get("key") or "candidate"
    return MATCH_ACTION_PRIORITIES.get(str(key), MATCH_ACTION_PRIORITIES["candidate"])[0]
