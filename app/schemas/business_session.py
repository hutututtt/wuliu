from typing import Any

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class BusinessSessionRead(TimestampedRead):
    id: int
    customer_id: int
    session_type: str
    status: str
    state: dict[str, Any]
    last_message_id: int | None
    customer_name: str | None = None
    customer_phone: str | None = None
    last_message_content: str | None = None
    completion_percent: int = 0
    missing_fields: list[str] = []
    suggested_reply: str | None = None


class BusinessSessionUpdate(BaseModel):
    status: str | None = None
    state: dict[str, Any] | None = None
