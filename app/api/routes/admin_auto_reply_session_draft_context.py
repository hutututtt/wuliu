from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _content_contains_literal,
)
from app.api.routes.admin_auto_reply_session_drafts import (
    _merge_existing_session_missing_reply_candidates,
)
from app.models import Customer, FollowUp


@dataclass(frozen=True)
class _SessionMissingReplyDraftContext:
    customer_id: int
    customer: Customer
    existing_follow_ups: list[FollowUp]
    existing: FollowUp | None
    candidates: list[_SessionMissingReplyDraftCandidate]


def _session_missing_reply_draft_context(
    db: Session,
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> _SessionMissingReplyDraftContext | None:
    if not candidates:
        return None
    customer_id = candidates[0].session.customer_id
    if any(candidate.session.customer_id != customer_id for candidate in candidates):
        raise HTTPException(status_code=400, detail="Sessions must belong to the same customer")
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    existing_follow_ups = db.scalars(
        select(FollowUp)
        .where(
            FollowUp.customer_id == customer_id,
            FollowUp.follow_type == "auto_reply",
            FollowUp.status == "open",
            or_(*[_content_contains_literal(candidate.marker) for candidate in candidates]),
        )
        .order_by(FollowUp.id.desc())
    ).all()
    merged_candidates = _merge_existing_session_missing_reply_candidates(
        db, existing_follow_ups, candidates
    )
    return _SessionMissingReplyDraftContext(
        customer_id=customer_id,
        customer=customer,
        existing_follow_ups=existing_follow_ups,
        existing=existing_follow_ups[0] if existing_follow_ups else None,
        candidates=merged_candidates,
    )
