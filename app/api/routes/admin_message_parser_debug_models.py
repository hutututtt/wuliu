from typing import Any

from pydantic import BaseModel, Field


class MessageParseDebugRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    customer_id: int | None = None


class MessageParseDebugRead(BaseModel):
    text: str
    customer_id: int | None
    customer_name: str | None = None
    classification: str
    parsed_result: dict[str, Any]
    ai_configured: bool
    context_session_count: int
