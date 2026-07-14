from pydantic import BaseModel, Field

from app.api.routes.admin_match_notice_result_models import MatchNoticeBatchDraftResultItem
from app.api.routes.admin_session_commit_models import SessionBatchCommitResultItem
from app.api.routes.admin_session_missing_reply_models import SessionMissingReplyDraftItem


class DispatchAutoAdvanceRequest(BaseModel):
    commit_ready_sessions: bool = True
    run_matching: bool = True
    draft_notices: bool = True
    draft_missing_replies: bool = True
    session_limit: int = Field(default=100, ge=1, le=500)
    match_limit: int = Field(default=200, ge=1, le=1000)


class DispatchAutoAdvanceRead(BaseModel):
    committed_sessions: int
    failed_sessions: int
    match_created: int
    match_updated: int
    drafted_notices: int
    failed_notices: int
    drafted_missing_replies: int = 0
    updated_missing_replies: int = 0
    failed_missing_replies: int = 0
    session_results: list[SessionBatchCommitResultItem] = Field(default_factory=list)
    notice_results: list[MatchNoticeBatchDraftResultItem] = Field(default_factory=list)
    missing_reply_results: list[SessionMissingReplyDraftItem] = Field(default_factory=list)
