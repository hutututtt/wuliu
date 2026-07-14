from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_context import _MatchReadContext
from app.models import MatchRecord


@dataclass(frozen=True)
class _MatchReadNoticeReadiness:
    cargo_block_reason: str | None
    cargo_ready: bool
    driver_block_reason: str | None
    driver_ready: bool


def _match_read_notice_readiness(
    db: Session,
    match: MatchRecord,
    context: _MatchReadContext,
    admin_attr: Callable[[str, Any], Any],
) -> _MatchReadNoticeReadiness:
    match_notice_target_readiness = admin_attr(
        "_match_notice_target_readiness", lambda *_args, **_kwargs: (False, None)
    )
    cargo_ready, cargo_block_reason = match_notice_target_readiness(
        match,
        context.cargo,
        context.vehicle,
        context.driver,
        context.cargo_customer,
        "cargo",
        db=db,
    )
    driver_ready, driver_block_reason = match_notice_target_readiness(
        match,
        context.cargo,
        context.vehicle,
        context.driver,
        context.driver_customer,
        "driver",
        db=db,
    )
    return _MatchReadNoticeReadiness(
        cargo_block_reason=cargo_block_reason,
        cargo_ready=cargo_ready,
        driver_block_reason=driver_block_reason,
        driver_ready=driver_ready,
    )
