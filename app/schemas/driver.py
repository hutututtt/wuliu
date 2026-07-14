from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class DriverBase(BaseModel):
    customer_id: int | None = None
    status: str = "available"
    driver_name: str | None = None
    phone: str | None = None
    plate_number: str | None = None
    truck_type: str | None = None
    truck_length: str | None = None
    capacity_ton: Decimal | None = None
    current_city: str | None = None
    current_address: str | None = None
    target_city: str | None = None
    target_address: str | None = None
    available_time: datetime | None = None
    remark: str | None = None


class DriverCreate(DriverBase):
    pass


class DriverUpdate(BaseModel):
    customer_id: int | None = None
    status: str | None = None
    driver_name: str | None = None
    phone: str | None = None
    plate_number: str | None = None
    truck_type: str | None = None
    truck_length: str | None = None
    capacity_ton: Decimal | None = None
    current_city: str | None = None
    current_address: str | None = None
    target_city: str | None = None
    target_address: str | None = None
    available_time: datetime | None = None
    remark: str | None = None


class DriverRead(DriverBase, TimestampedRead):
    id: int
    customer_name: str | None = None
    customer_phone: str | None = None
