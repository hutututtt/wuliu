from typing import Any

from app.api.routes.admin_models import SessionMissingReplyDraftItem
from app.models import BusinessSession, Customer, FollowUp


def _session_missing_reply_error_items(
    *,
    candidates: list[Any],
    customer_id: int,
    error: str,
) -> list[SessionMissingReplyDraftItem]:
    return [
        SessionMissingReplyDraftItem(
            session_id=candidate.session.id,
            ok=False,
            customer_id=customer_id,
            error=error,
        )
        for candidate in candidates
    ]


def _session_missing_reply_success_items(
    *,
    opened: list[tuple[FollowUp, bool, str, list[str], BusinessSession]],
    customer: Customer | None,
    customer_id: int,
) -> list[SessionMissingReplyDraftItem]:
    return [
        SessionMissingReplyDraftItem(
            session_id=session.id,
            ok=True,
            customer_id=customer_id,
            customer_name=customer.name if customer else None,
            customer_phone=customer.phone if customer else None,
            follow_up_id=follow_up.id,
            content=content,
            missing_fields=missing_fields,
            created=created,
        )
        for follow_up, created, content, missing_fields, session in opened
    ]
