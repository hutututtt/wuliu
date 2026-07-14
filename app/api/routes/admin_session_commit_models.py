from pydantic import BaseModel, Field


class SessionCommitRead(BaseModel):
    session_id: int
    entity_type: str
    entity_id: int
    created: bool
    match_created: int = 0
    match_updated: int = 0


class SessionBatchCommitRequest(BaseModel):
    session_ids: list[int] = Field(min_length=1, max_length=100)


class SessionBatchCommitResultItem(BaseModel):
    session_id: int
    ok: bool
    entity_type: str | None = None
    entity_id: int | None = None
    created: bool | None = None
    error: str | None = None


class SessionBatchCommitResult(BaseModel):
    committed: int
    failed: int
    results: list[SessionBatchCommitResultItem]
