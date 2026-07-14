from pydantic import BaseModel


class MatchNoticeBatchManualMarkResultItem(BaseModel):
    match_id: int
    target: str
    ok: bool
    customer_id: int | None = None
    error: str | None = None


class MatchNoticeBatchManualMarkResult(BaseModel):
    marked: int
    failed: int
    results: list[MatchNoticeBatchManualMarkResultItem]


class MatchNoticeBatchDraftResultItem(BaseModel):
    match_id: int
    target: str
    ok: bool
    customer_id: int | None = None
    content: str | None = None
    error: str | None = None


class MatchNoticeBatchDraftResult(BaseModel):
    drafted: int
    failed: int
    results: list[MatchNoticeBatchDraftResultItem]


class MatchNoticeBatchSendResultItem(BaseModel):
    match_id: int
    target: str
    ok: bool
    customer_id: int | None = None
    message_id: int | None = None
    external_msg_id: str | None = None
    error: str | None = None
    follow_up_id: int | None = None


class MatchNoticeBatchSendResult(BaseModel):
    sent: int
    failed: int
    results: list[MatchNoticeBatchSendResultItem]
