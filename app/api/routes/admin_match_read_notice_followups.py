from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_context import _MatchReadContext
from app.api.routes.admin_match_read_notice_readiness import _MatchReadNoticeReadiness
from app.api.routes.admin_match_read_notice_sync import (
    _match_notice_sync_is_final,
    _match_notice_sync_mode,
)
from app.models import MatchRecord


def _sync_match_read_notice_follow_up_state(
    db: Session,
    match: MatchRecord,
    context: _MatchReadContext,
    notice_readiness: _MatchReadNoticeReadiness,
    *,
    sync_notice_follow_ups: bool | str,
    admin_attr: Callable[[str, Any], Any],
) -> bool:
    close_notice_block_follow_up = admin_attr(
        "_close_notice_block_follow_up", lambda *_args, **_kwargs: False
    )
    ensure_notice_block_follow_up = admin_attr(
        "_ensure_notice_block_follow_up", lambda *_args, **_kwargs: False
    )
    changed = False
    sync_mode = _match_notice_sync_mode(sync_notice_follow_ups)
    if sync_mode == "none":
        return False
    if _match_notice_sync_is_final(match):
        changed = close_notice_block_follow_up(
            db, context.cargo.customer_id if context.cargo else None, match.id, "cargo"
        ) or changed
        changed = close_notice_block_follow_up(
            db, context.driver.customer_id if context.driver else None, match.id, "driver"
        ) or changed
        return changed
    if notice_readiness.cargo_ready:
        changed = close_notice_block_follow_up(
            db, context.cargo.customer_id if context.cargo else None, match.id, "cargo"
        ) or changed
    elif sync_mode == "full":
        changed = ensure_notice_block_follow_up(
            db,
            context.cargo.customer_id if context.cargo else None,
            match,
            "cargo",
            notice_readiness.cargo_block_reason,
        ) or changed
    if notice_readiness.driver_ready:
        changed = close_notice_block_follow_up(
            db, context.driver.customer_id if context.driver else None, match.id, "driver"
        ) or changed
    elif sync_mode == "full":
        changed = ensure_notice_block_follow_up(
            db,
            context.driver.customer_id if context.driver else None,
            match,
            "driver",
            notice_readiness.driver_block_reason,
        ) or changed
    return changed
