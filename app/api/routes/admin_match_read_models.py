import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_context import (
    _match_read_context,
)
from app.api.routes.admin_match_notice_detail_presenters import (
    _match_details_with_effective_notice_statuses,
)
from app.api.routes.admin_match_read_notice_sync import (
    _notice_block_sync_source_matches,
)
from app.api.routes.admin_match_read_notice_readiness import (
    _match_read_notice_readiness,
)
from app.api.routes.admin_match_read_notice_followups import (
    _sync_match_read_notice_follow_up_state,
)
from app.api.routes.admin_match_read_payloads import _match_read_payload
from app.models import MatchRecord
from app.schemas.match import MatchRecordRead


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_read(
    db: Session,
    match: MatchRecord,
    *,
    sync_notice_follow_ups: bool | str = True,
) -> MatchRecordRead:
    context = _match_read_context(db, match)
    notice_readiness = _match_read_notice_readiness(db, match, context, _admin_attr)
    notice_follow_up_changed = _sync_match_read_notice_follow_up_state(
        db,
        match,
        context,
        notice_readiness,
        sync_notice_follow_ups=sync_notice_follow_ups,
        admin_attr=_admin_attr,
    )
    if notice_follow_up_changed:
        db.info["notice_follow_up_changed"] = True
    return _match_read_payload(
        db,
        match,
        context,
        cargo_notice_ready=notice_readiness.cargo_ready,
        cargo_block_reason=notice_readiness.cargo_block_reason,
        driver_notice_ready=notice_readiness.driver_ready,
        driver_block_reason=notice_readiness.driver_block_reason,
        admin_attr=_admin_attr,
    )


def _sync_notice_block_follow_ups(
    db: Session, matches: list[MatchRecord] | None = None
) -> None:
    items = matches
    if items is None:
        items = _notice_block_sync_source_matches(db)
    for match in items:
        _admin_attr("_match_read", _match_read)(db, match)
    if db.info.pop("notice_follow_up_changed", False):
        db.commit()
