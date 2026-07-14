from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes import admin_session_commits, admin_session_missing_replies, admin_session_updates
from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_auto_advance_completion import _complete_auto_advance_dispatch
from app.api.routes.admin_auto_advance_drafts import _auto_advance_draft_missing_replies, _auto_advance_draft_notices
from app.api.routes.admin_auto_advance_matching import _auto_advance_run_matching
from app.api.routes.admin_auto_advance_session_commits import _auto_advance_commit_ready_sessions
from app.api.routes.admin_models import (
    DispatchAutoAdvanceRead,
    DispatchAutoAdvanceRequest,
    MatchNoticeBatchDraftResultItem,
    SessionBatchCommitResultItem,
    SessionMissingReplyDraftItem,
)
from app.api.routes.admin_session_commits import (
    _commit_business_session,
    commit_business_session,
    commit_business_sessions,
)
from app.api.routes.admin_session_missing_replies import create_session_missing_reply_drafts
from app.api.routes.admin_session_updates import update_business_session
from app.db.session import get_db
from app.services.dedupe_service import DispatchDedupeService

router = APIRouter()
router.include_router(admin_session_commits.router)
router.include_router(admin_session_missing_replies.router)
router.include_router(admin_session_updates.router)


@router.post("/dispatch/auto-advance", response_model=DispatchAutoAdvanceRead)
def auto_advance_dispatch(
    payload: DispatchAutoAdvanceRequest,
    db: Session = Depends(get_db),
) -> DispatchAutoAdvanceRead:
    session_results: list[SessionBatchCommitResultItem] = []
    notice_results: list[MatchNoticeBatchDraftResultItem] = []
    missing_reply_results: list[SessionMissingReplyDraftItem] = []
    match_result = {"created": 0, "updated": 0, "skipped": 0}
    dedupe_before = _admin_attr("DispatchDedupeService", DispatchDedupeService)(db).cleanup(
        commit=False
    )

    if payload.commit_ready_sessions:
        commit_result = _auto_advance_commit_ready_sessions(
            db,
            session_limit=payload.session_limit,
            admin_attr=_admin_attr,
        )
        session_results = commit_result.session_results
        match_result["created"] += commit_result.match_result["created"]
        match_result["updated"] += commit_result.match_result["updated"]

    if payload.run_matching:
        full_match_result = _auto_advance_run_matching(db, admin_attr=_admin_attr)
        match_result["created"] += full_match_result["created"]
        match_result["updated"] += full_match_result["updated"]
        match_result["skipped"] += full_match_result["skipped"]

    if payload.draft_notices:
        notice_results = _auto_advance_draft_notices(
            db,
            match_limit=payload.match_limit,
            admin_attr=_admin_attr,
        )

    if payload.draft_missing_replies:
        missing_reply_results = _auto_advance_draft_missing_replies(
            db,
            session_limit=payload.session_limit,
            admin_attr=_admin_attr,
        )

    return _complete_auto_advance_dispatch(
        db,
        session_results=session_results,
        notice_results=notice_results,
        missing_reply_results=missing_reply_results,
        match_result=match_result,
        dedupe_before=dedupe_before,
        session_limit=payload.session_limit,
        match_limit=payload.match_limit,
        admin_attr=_admin_attr,
    )
