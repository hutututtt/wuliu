from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import TimestampedRead


class MessageRead(TimestampedRead):
    id: int
    customer_id: int | None
    customer_name: str | None = None
    customer_phone: str | None = None
    customer_avatar_url: str | None = None
    source: str
    external_msg_id: str | None
    sender_type: str
    msg_type: str
    content: str | None
    processed_content: str | None
    media_id: str | None
    raw_payload: dict[str, Any] | None
    classification: str | None
    parsed_result: dict[str, Any] | None
    business_records: list[dict[str, Any]] = Field(default_factory=list)
    parsing_meta: dict[str, Any] | None = None
    training_label: str | None = None
    training_note: str | None = None
    training_labeled_at: datetime | None = None


class MessageListRead(BaseModel):
    items: list[MessageRead]
    total: int
    limit: int
    offset: int
    has_more: bool
