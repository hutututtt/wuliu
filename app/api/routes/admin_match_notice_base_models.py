from datetime import datetime

from pydantic import BaseModel, Field


class MatchNoticeRead(BaseModel):
    target: str
    customer_id: int
    content: str


class MatchNoticeDraftItem(BaseModel):
    target: str
    customer_id: int | None = None
    ready: bool
    content: str | None = None
    block_reason: str | None = None


class MatchNoticeBundleRead(BaseModel):
    match_id: int
    notices: list[MatchNoticeDraftItem]
    ready_count: int
    blocked_count: int


class MatchNoticeQueueItem(BaseModel):
    match_id: int
    match_status: str | None = None
    target: str
    status: str
    customer_id: int | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    content: str | None = None
    block_reason: str | None = None
    manual: bool = False
    manual_note: str | None = None
    manual_sent_at: str | None = None
    last_error: str | None = None
    last_failed_at: str | None = None
    cargo_route: str
    cargo_summary: str
    driver_summary: str
    updated_at: datetime | None = None


class MatchNoticeSendItem(BaseModel):
    match_id: int
    target: str = Field(pattern="^(cargo|driver)$")
