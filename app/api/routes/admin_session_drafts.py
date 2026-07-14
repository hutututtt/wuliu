from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_models import (
    SessionReplyDraftBatchItem,
    SessionReplyDraftBatchRead,
    SessionReplyDraftBatchRequest,
    SessionReplyDraftRead,
)
from app.api.routes.admin_session_draft_results import (
    _session_reply_draft_batch_read,
    _session_reply_draft_counts,
    _session_reply_draft_read,
)
from app.api.routes.admin_session_draft_selection import _unique_session_ids
from app.db.session import get_db
from app.models import BusinessSession, Customer
from app.services.session_completion import session_completion

router = APIRouter()


def _session_reply_draft(db: Session, session_id: int) -> SessionReplyDraftRead:
    session = db.get(BusinessSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    customer = db.get(Customer, session.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    completion = session_completion(session.session_type, session.state or {})
    content = completion.get("suggested_reply")
    if not content:
        session_type_label = "车源" if session.session_type == "driver" else "货源"
        content = f"{session_type_label}信息已经记录完整，我这边继续给您匹配。"
    return _session_reply_draft_read(
        session_id=session.id,
        customer_id=session.customer_id,
        content=content,
        missing_fields=completion["missing_fields"],
    )


@router.post("/sessions/reply-drafts", response_model=SessionReplyDraftBatchRead)
def get_session_reply_drafts(
    payload: SessionReplyDraftBatchRequest,
    db: Session = Depends(get_db),
) -> SessionReplyDraftBatchRead:
    results: list[SessionReplyDraftBatchItem] = []
    for session_id in _unique_session_ids(payload.session_ids):
        try:
            draft = _session_reply_draft(db, session_id)
            customer = db.get(Customer, draft.customer_id)
            results.append(
                SessionReplyDraftBatchItem(
                    session_id=draft.session_id,
                    ok=True,
                    customer_id=draft.customer_id,
                    customer_name=customer.name if customer else None,
                    customer_phone=customer.phone if customer else None,
                    content=draft.content,
                    missing_fields=draft.missing_fields,
                )
            )
        except HTTPException as exc:
            results.append(
                SessionReplyDraftBatchItem(
                    session_id=session_id,
                    ok=False,
                    error=str(exc.detail),
                )
            )
    drafted, failed = _session_reply_draft_counts(results)
    return _session_reply_draft_batch_read(results, drafted=drafted, failed=failed)


@router.get("/sessions/{session_id}/reply-draft", response_model=SessionReplyDraftRead)
def get_session_reply_draft(
    session_id: int,
    db: Session = Depends(get_db),
) -> SessionReplyDraftRead:
    return _session_reply_draft(db, session_id)
