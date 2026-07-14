from pydantic import BaseModel, Field


class ReprocessResult(BaseModel):
    processed: int
    business_updates: int
    ready_follow_ups: int = 0


class MessageProcessedContentUpdate(BaseModel):
    processed_content: str | None = Field(default=None, max_length=4000)
    reprocess: bool = True
