from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import TimestampedRead


class FollowUpBase(BaseModel):
    follow_type: str = "manual"
    title: str = Field(min_length=1, max_length=128)
    content: str | None = None
    due_at: datetime | None = None


class FollowUpCreate(FollowUpBase):
    pass


class FollowUpUpdate(BaseModel):
    status: str | None = None
    follow_type: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=128)
    content: str | None = None
    due_at: datetime | None = None
    completed_at: datetime | None = None


class FollowUpRead(FollowUpBase, TimestampedRead):
    id: int
    customer_id: int
    status: str
    completed_at: datetime | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
