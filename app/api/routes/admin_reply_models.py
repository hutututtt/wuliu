from pydantic import BaseModel, Field


class ReplyCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    match_id: int | None = None
    notice_target: str | None = Field(default=None, pattern="^(cargo|driver)$")
