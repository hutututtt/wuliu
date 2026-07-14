from pydantic import BaseModel, Field


class SessionReplyDraftRead(BaseModel):
    session_id: int
    customer_id: int
    content: str
    missing_fields: list[str] = Field(default_factory=list)


class SessionReplyDraftBatchRequest(BaseModel):
    session_ids: list[int] = Field(min_length=1, max_length=100)


class SessionReplyDraftBatchItem(BaseModel):
    session_id: int
    ok: bool
    customer_id: int | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    content: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    error: str | None = None


class SessionReplyDraftBatchRead(BaseModel):
    drafted: int
    failed: int
    results: list[SessionReplyDraftBatchItem]
