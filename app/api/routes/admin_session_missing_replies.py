from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_models import SessionMissingReplyDraftRead, SessionMissingReplyDraftRequest
from app.api.routes.admin_session_missing_reply_candidates import (
    _session_missing_reply_candidates_by_customer,
)
from app.api.routes.admin_session_missing_reply_opening import (
    _session_missing_reply_items_for_customer,
)
from app.api.routes.admin_session_missing_reply_results import (
    _session_missing_reply_counts,
    _session_missing_reply_log_changes,
    _session_missing_reply_read,
    _session_missing_reply_summary,
)
from app.api.routes.admin_session_missing_reply_selection import _missing_reply_session_ids
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db

router = APIRouter()


@router.post("/sessions/missing-reply-drafts", response_model=SessionMissingReplyDraftRead)
def create_session_missing_reply_drafts(
    payload: SessionMissingReplyDraftRequest,
    db: Session = Depends(get_db),
) -> SessionMissingReplyDraftRead:
    session_ids = _missing_reply_session_ids(
        db,
        requested_session_ids=payload.session_ids,
        limit=payload.limit,
    )
    results, candidates_by_customer = _session_missing_reply_candidates_by_customer(
        db,
        session_ids,
        limit=payload.limit,
        admin_attr=_admin_attr,
    )

    for customer_id, candidates in candidates_by_customer.items():
        results.extend(
            _session_missing_reply_items_for_customer(
                db,
                customer_id=customer_id,
                candidates=candidates,
                admin_attr=_admin_attr,
            )
        )

    drafted, updated, failed = _session_missing_reply_counts(results)
    if drafted or updated:
        _admin_attr("_log_operation", _log_operation)(
            db,
            action="draft_missing_reply",
            entity_type="session",
            entity_id=None,
            summary=_session_missing_reply_summary(
                drafted=drafted,
                updated=updated,
                failed=failed,
            ),
            changes=_session_missing_reply_log_changes(
                results,
                drafted=drafted,
                updated=updated,
                failed=failed,
            ),
        )
    db.commit()
    return _session_missing_reply_read(
        results,
        drafted=drafted,
        updated=updated,
        failed=failed,
    )
