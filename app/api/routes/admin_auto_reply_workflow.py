import sys
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessSession, Cargo, Customer, FollowUp, MatchRecord, Vehicle
from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _auto_reply_draft_marker_groups,
    _auto_reply_draft_markers,
    _auto_reply_follow_up_suggested_text,
    _content_contains_literal,
    _grouped_missing_fields_text,
    _grouped_missing_reply_content,
    _location_text,
    _match_missing_reply_context,
    _match_missing_reply_marker,
    _missing_reply_fragment,
    _ready_business_session_ids,
    _session_missing_reply_marker,
    _session_missing_reply_marker_session_id,
    _session_missing_reply_marker_session_ids,
)
from app.api.routes.admin_auto_reply_failed_followups import (
    _close_reply_failed_follow_ups,
    _ensure_reply_failed_follow_up,
)
from app.api.routes.admin_auto_reply_match_followups import (
    _close_match_missing_reply_draft,
    _close_notice_block_follow_up,
    _ensure_match_missing_reply_draft,
    _ensure_notice_block_follow_up,
    _match_notice_reply_prompt,
)
from app.api.routes.admin_auto_reply_session_drafts import (
    _merge_existing_session_missing_reply_candidates,
    _session_missing_reply_candidate,
)
from app.api.routes.admin_auto_reply_session_draft_opening import (
    _open_session_missing_reply_draft_candidates,
)
from app.api.routes.admin_auto_reply_post_send import (
    _close_duplicate_auto_reply_drafts,
    _record_sent_auto_reply_history,
    _refresh_partial_auto_reply_drafts_after_send,
)
from app.api.routes.admin_auto_reply_match_sessions import (
    _seed_match_missing_reply_session,
)
from app.api.routes.admin_auto_reply_match_validation import (
    _validate_match_missing_reply_before_send,
)
from app.api.routes.admin_auto_reply_session_validation import (
    _validate_session_missing_reply_before_send,
)


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default
