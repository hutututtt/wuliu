import sys
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _session_missing_reply_marker,
    _session_missing_reply_marker_session_ids,
)
from app.models import BusinessSession, FollowUp


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _session_missing_reply_candidate(
    db: Session,
    session: BusinessSession,
) -> _SessionMissingReplyDraftCandidate:
    draft = _admin_attr("_session_reply_draft", None)(db, session.id)
    missing_fields = draft.missing_fields or []
    if not missing_fields:
        raise HTTPException(status_code=409, detail="Session has no missing fields")
    return _SessionMissingReplyDraftCandidate(
        session=session,
        content=draft.content,
        missing_fields=missing_fields,
        marker=_session_missing_reply_marker(session.id),
    )


def _merge_existing_session_missing_reply_candidates(
    db: Session,
    existing_follow_ups: list[FollowUp],
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> list[_SessionMissingReplyDraftCandidate]:
    if not existing_follow_ups:
        return candidates
    merged = list(candidates)
    seen = {candidate.session.id for candidate in candidates}
    for follow_up in existing_follow_ups:
        for session_id in _session_missing_reply_marker_session_ids(follow_up.content):
            if session_id in seen:
                continue
            session = db.get(BusinessSession, session_id)
            if session is None or session.status != "collecting":
                continue
            try:
                candidate = _session_missing_reply_candidate(db, session)
            except HTTPException:
                continue
            if candidate.session.customer_id != follow_up.customer_id:
                continue
            merged.append(candidate)
            seen.add(session_id)
    return sorted(merged, key=lambda candidate: candidate.session.id)
