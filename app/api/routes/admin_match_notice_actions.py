from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes import (
    admin_match_notice_draft_actions,
    admin_match_notice_manual_actions,
    admin_match_notice_send_actions,
)
from app.api.routes.admin_match_notice_draft_actions import (
    auto_draft_match_notices,
    draft_match_notices,
)
from app.api.routes.admin_match_notice_manual_actions import (
    _mark_match_notice_manual_sent,
    mark_match_notice_manual_sent,
    mark_match_notices_manual_sent,
)
from app.api.routes.admin_match_notice_send_actions import send_match_notices
from app.api.routes.admin_models import (
    MatchNoticeBundleRead,
    MatchNoticeRead,
)
from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_match_notice_action_results import (
    _notice_bundle_log_changes,
    _notice_bundle_summary,
)
from app.api.routes.admin_match_notice_single_actions import _draft_single_match_notice
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()
router.include_router(admin_match_notice_send_actions.router)
router.include_router(admin_match_notice_manual_actions.router)
router.include_router(admin_match_notice_draft_actions.router)


def _query_value(value, default=None):
    return default if value.__class__.__module__ == "fastapi.params" else value


@router.get("/matches/{match_id}/notice", response_model=MatchNoticeRead)
def get_match_notice(
    match_id: int,
    target: str = Query(pattern="^(cargo|driver)$"),
    db: Session = Depends(get_db),
) -> MatchNoticeRead:
    target = _query_value(target)
    return _draft_single_match_notice(match_id, target, db)


@router.post("/matches/{match_id}/notice-bundle", response_model=MatchNoticeBundleRead)
def create_match_notice_bundle(
    match_id: int,
    db: Session = Depends(get_db),
) -> MatchNoticeBundleRead:
    bundle = _admin_attr("_build_notice_bundle", None)(db, match_id)
    _admin_attr("_log_operation", _log_operation)(
        db,
        action="draft_notice",
        entity_type="match",
        entity_id=match_id,
        summary=_notice_bundle_summary(match_id),
        changes=_notice_bundle_log_changes(bundle),
    )
    db.commit()
    return bundle
