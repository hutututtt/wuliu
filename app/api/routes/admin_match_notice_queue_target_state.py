import sys
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_queue_context import _MatchNoticeQueueContext
from app.api.routes.admin_match_notice_read_helpers import _notice_display_status
from app.models import Customer, MatchRecord


@dataclass(frozen=True)
class _MatchNoticeQueueTargetState:
    block_reason: str | None
    customer: Customer | None
    display_status: str
    notice: dict[str, Any] | None
    ready: bool
    status_value: str


def admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_queue_notice_for_target(
    match: MatchRecord,
    target: str,
) -> dict[str, Any] | None:
    notices = (match.details or {}).get("notices") or {}
    notice = notices.get(target) if isinstance(notices, dict) else None
    return notice if isinstance(notice, dict) else None


def _match_notice_queue_target_state(
    db: Session,
    match: MatchRecord,
    context: _MatchNoticeQueueContext,
    target: str,
) -> _MatchNoticeQueueTargetState:
    customer = context.cargo_customer if target == "cargo" else context.driver_customer
    match_notice_target_readiness = admin_attr(
        "_match_notice_target_readiness", lambda *_args, **_kwargs: (False, None)
    )
    match_notice_effective_status = admin_attr(
        "_match_notice_effective_status",
        lambda _notice, ready, **_kwargs: "unnotified" if ready else "blocked",
    )
    ready, block_reason = match_notice_target_readiness(
        match,
        context.cargo,
        context.vehicle,
        context.driver,
        customer,
        target,
        db=db,
    )
    notice = _match_notice_queue_notice_for_target(match, target)
    status_value = match_notice_effective_status(
        notice,
        ready,
        match=match,
        cargo=context.cargo,
        driver=context.driver,
        cargo_customer=context.cargo_customer,
        driver_customer=context.driver_customer,
        target=target,
    )
    return _MatchNoticeQueueTargetState(
        block_reason=block_reason,
        customer=customer,
        display_status=_notice_display_status(status_value),
        notice=notice,
        ready=ready,
        status_value=status_value,
    )
