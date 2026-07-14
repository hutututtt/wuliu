from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class MatchRecordRead(TimestampedRead):
    id: int
    cargo_id: int
    vehicle_id: int
    driver_id: int | None = None  # 兼容性字段，从 vehicle_id 推导
    cargo_customer_id: int | None = None
    cargo_customer_name: str | None = None
    cargo_customer_phone: str | None = None
    driver_customer_id: int | None = None
    driver_customer_name: str | None = None
    driver_customer_phone: str | None = None
    cargo_notice_ready: bool = False
    cargo_notice_block_reason: str | None = None
    driver_notice_ready: bool = False
    driver_notice_block_reason: str | None = None
    notice_status: str | None = None
    match_summary: dict[str, Any] | None = None
    score: Decimal
    status: str
    reason: str | None
    details: dict[str, Any] | None = None


class MatchRecordUpdate(BaseModel):
    status: str | None = None
    reason: str | None = None
