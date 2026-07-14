from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_auto_reply_marker_parsing import (
    _auto_reply_draft_marker_groups,
    _auto_reply_draft_markers,
    _match_missing_reply_context,
    _match_missing_reply_marker,
    _session_missing_reply_marker,
    _session_missing_reply_marker_session_id,
    _session_missing_reply_marker_session_ids,
)
from app.api.routes.admin_auto_reply_text import (
    _SessionMissingReplyDraftCandidate,
    _auto_reply_advice_prefix,
    _auto_reply_follow_up_suggested_text,
    _auto_reply_metadata_line,
    _grouped_missing_fields_text,
    _grouped_missing_reply_content,
    _location_text,
    _missing_reply_fragment,
)
from app.models import BusinessSession, FollowUp


def _content_contains_literal(value: str):
    escaped = (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return FollowUp.content.like(f"%{escaped}%", escape="\\")


def _ready_business_session_ids(db: Session, limit: int) -> list[int]:
    return [
        int(session_id)
        for session_id in db.scalars(
            select(BusinessSession.id)
            .where(BusinessSession.status == "ready")
            .order_by(BusinessSession.updated_at.asc(), BusinessSession.id.asc())
            .limit(limit)
        ).all()
    ]


__all__ = [
    "_SessionMissingReplyDraftCandidate",
    "_auto_reply_advice_prefix",
    "_auto_reply_draft_marker_groups",
    "_auto_reply_draft_markers",
    "_auto_reply_follow_up_suggested_text",
    "_auto_reply_metadata_line",
    "_content_contains_literal",
    "_grouped_missing_fields_text",
    "_grouped_missing_reply_content",
    "_location_text",
    "_match_missing_reply_context",
    "_match_missing_reply_marker",
    "_missing_reply_fragment",
    "_ready_business_session_ids",
    "_session_missing_reply_marker",
    "_session_missing_reply_marker_session_id",
    "_session_missing_reply_marker_session_ids",
]
