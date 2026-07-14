import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_queue_summary import _notice_queue_summary
from app.api.routes.admin_match_notice_readiness_reasons import (
    _notice_readiness,
)
from app.api.routes.admin_match_notice_business_readiness import (
    _match_business_notice_readiness,
)
from app.api.routes.admin_match_notice_block_followup_sync import (
    _sync_notice_block_follow_up_for_target,
    _sync_notice_block_follow_ups_for_match,
)
from app.api.routes.admin_match_notice_recommendation_precheck import (
    _commit_if_precheck_changed,
    _match_current_recommendation_readiness,
    _reopen_cargo_if_without_active_match,
)
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_target_readiness(
    match: MatchRecord,
    cargo: Cargo | None,
    vehicle: Vehicle | None,
    driver: Driver | None,
    customer: Customer | None,
    target: str,
    *,
    db: Session | None = None,
    recheck_current_match: bool = False,
) -> tuple[bool, str | None]:
    channel_ready, channel_reason = _admin_attr("_notice_readiness", _notice_readiness)(
        customer
    )
    if not channel_ready:
        return False, channel_reason
    business_ready, business_reason = _admin_attr(
        "_match_business_notice_readiness", _match_business_notice_readiness
    )(
        match,
        cargo,
        vehicle,
        driver,
        db=db,
        recheck_current_match=recheck_current_match,
    )
    if not business_ready:
        return False, business_reason
    if target not in {"cargo", "driver"}:
        return False, "通知对象无效"
    return True, None


