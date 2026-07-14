from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_models import SessionMissingReplyDraftItem
from app.models import BusinessSession


def _session_missing_reply_candidates_by_customer(
    db: Session,
    session_ids: list[int],
    *,
    limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> tuple[list[SessionMissingReplyDraftItem], dict[int, list[Any]]]:
    results: list[SessionMissingReplyDraftItem] = []
    candidates_by_customer: dict[int, list[Any]] = {}
    for session_id in session_ids[:limit]:
        session = db.get(BusinessSession, session_id)
        if session is None:
            results.append(
                SessionMissingReplyDraftItem(
                    session_id=session_id,
                    ok=False,
                    error="Session not found",
                )
            )
            continue
        if session.status != "collecting":
            results.append(
                SessionMissingReplyDraftItem(
                    session_id=session_id,
                    ok=False,
                    customer_id=session.customer_id,
                    error="Session is not collecting",
                )
            )
            continue
        try:
            candidate = admin_attr("_session_missing_reply_candidate", None)(db, session)
        except HTTPException as exc:
            results.append(
                SessionMissingReplyDraftItem(
                    session_id=session_id,
                    ok=False,
                    customer_id=session.customer_id,
                    error=str(exc.detail),
                )
            )
            continue
        candidates_by_customer.setdefault(session.customer_id, []).append(candidate)
    return results, candidates_by_customer
