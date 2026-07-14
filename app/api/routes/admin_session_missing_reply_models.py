from pydantic import BaseModel, Field


class SessionMissingReplyDraftRequest(BaseModel):
    session_ids: list[int] | None = Field(default=None, max_length=100)
    limit: int = Field(default=100, ge=1, le=500)


class SessionMissingReplyDraftItem(BaseModel):
    session_id: int
    ok: bool
    customer_id: int | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    follow_up_id: int | None = None
    content: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    created: bool | None = None
    error: str | None = None


class SessionMissingReplyDraftRead(BaseModel):
    drafted: int
    updated: int
    failed: int
    results: list[SessionMissingReplyDraftItem]
