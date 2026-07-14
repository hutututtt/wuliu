from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class CustomerBase(BaseModel):
    customer_type: str = "unknown"
    name: str | None = None
    phone: str | None = None
    wecom_external_userid: str | None = None
    wecom_open_kfid: str | None = None
    wecom_unionid: str | None = None
    avatar_url: str | None = None
    gender: str | None = None
    source_channel: str | None = None
    credit_level: str | None = None
    tags: list[str] | None = None
    common_routes: list[dict[str, Any]] | None = None
    remark: str | None = None


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    customer_type: str | None = None
    name: str | None = None
    phone: str | None = None
    wecom_external_userid: str | None = None
    wecom_open_kfid: str | None = None
    wecom_unionid: str | None = None
    avatar_url: str | None = None
    gender: str | None = None
    source_channel: str | None = None
    credit_level: str | None = None
    tags: list[str] | None = None
    common_routes: list[dict[str, Any]] | None = None
    remark: str | None = None


class CustomerRead(CustomerBase, TimestampedRead):
    id: int
    latest_message_at: datetime | None = None
    latest_message_content: str | None = None
    latest_message_sender_type: str | None = None
    needs_reply: bool = False
