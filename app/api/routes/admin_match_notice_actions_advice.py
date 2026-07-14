import sys
from typing import Any

from app.api.routes.admin_match_notice_action_payloads import (
    _match_notice_blocked_after_reach_action,
    _match_notice_failed_action_payload,
    _match_notice_follow_up_action,
    _match_notice_remaining_draft_action,
    _match_notice_stale_action,
    _match_notice_wait_reply_action,
    _match_pending_blocked_notice_action,
    _match_pending_draft_notice_action,
)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_failed_action(notices: dict[str, Any]) -> dict[str, str | int] | None:
    match_notice_failed = _admin_attr("_match_notice_failed", lambda _notice: False)
    notice_failed = any(
        match_notice_failed(notice)
        for notice in notices.values()
        if isinstance(notice, dict)
    )
    if not notice_failed:
        return None
    return _match_notice_failed_action_payload()


def _match_reached_notice_action(
    notice_statuses: set[str],
) -> dict[str, str | int] | None:
    if "blocked" in notice_statuses and notice_statuses & {"sent", "manual_sent"}:
        return _match_notice_blocked_after_reach_action()
    if ("unnotified" in notice_statuses or "stale" in notice_statuses) and notice_statuses & {
        "sent",
        "manual_sent",
    }:
        return _match_notice_follow_up_action(notice_statuses)
    if "drafted" in notice_statuses and notice_statuses & {"sent", "manual_sent"}:
        return _match_notice_remaining_draft_action()
    if notice_statuses & {"sent", "manual_sent"}:
        return _match_notice_wait_reply_action()
    if "stale" in notice_statuses:
        return _match_notice_stale_action()
    return None


def _match_pending_notice_action(
    notice_statuses: set[str],
) -> dict[str, str | int] | None:
    if "drafted" in notice_statuses:
        return _match_pending_draft_notice_action()
    if "blocked" in notice_statuses:
        return _match_pending_blocked_notice_action()
    return None
