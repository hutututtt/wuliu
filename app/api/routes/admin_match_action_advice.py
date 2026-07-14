import sys
from typing import Any

from app.api.routes.admin_match_action_statuses import (
    _match_action_payload,
    _match_auto_notice_ready,
    _match_notice_target_statuses,
)
from app.api.routes.admin_match_action_context import (
    _match_action_context,
    _match_business_blocking_reason_text,
)
from app.api.routes.admin_match_completeness import _match_business_completeness
from app.api.routes.admin_match_notice_actions_advice import (
    _match_notice_failed_action,
    _match_pending_notice_action,
    _match_reached_notice_action,
)
from app.api.routes.admin_match_action_payloads import (
    _match_candidate_action,
    _match_complete_info_action,
    _match_confirm_time_action,
    _match_fill_geo_action,
    _match_manual_review_action,
    _match_notify_now_action,
)
from app.api.routes.admin_match_terminal_actions import _match_terminal_status_action
from app.models import MatchRecord


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_action_advice(match: MatchRecord, geo_quality: str) -> dict[str, str | int]:
    business_completeness = _admin_attr(
        "_match_business_completeness", _match_business_completeness
    )(match)
    target_notice_statuses = _admin_attr(
        "_match_notice_target_statuses", _match_notice_target_statuses
    )(match)
    context = _match_action_context(
        match,
        business_completeness=business_completeness,
        target_notice_statuses=target_notice_statuses,
    )
    terminal_action = _match_terminal_status_action(match.status)
    if terminal_action:
        return terminal_action
    notice_failed_action = _match_notice_failed_action(context.notices)
    if notice_failed_action:
        return notice_failed_action
    if geo_quality == "low":
        return _match_fill_geo_action()
    if context.risk_verdict == "risk":
        return _match_manual_review_action()
    reached_notice_action = _match_reached_notice_action(context.notice_statuses)
    if reached_notice_action:
        return reached_notice_action
    if context.time_verdict in {"early", "too_early", "late", "conflict"}:
        return _match_confirm_time_action()
    if not context.business_completeness.get("ready_for_notice", True):
        reasons = _match_business_blocking_reason_text(context.business_completeness)
        return _match_complete_info_action(reasons)
    pending_notice_action = _match_pending_notice_action(context.notice_statuses)
    if pending_notice_action:
        return pending_notice_action
    if float(match.score or 0) >= 80 and geo_quality == "high":
        return _match_notify_now_action()
    return _match_candidate_action()
