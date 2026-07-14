from typing import Any

from pydantic import BaseModel


class FollowUpReplySendRead(BaseModel):
    follow_up_id: int
    customer_id: int
    sent: bool
    message_id: int | None = None
    error: dict[str, Any] | None = None
