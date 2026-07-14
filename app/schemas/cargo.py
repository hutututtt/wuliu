from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class CargoBase(BaseModel):
    customer_id: int | None = None
    status: str = "collecting"
    from_city: str | None = None
    from_address: str | None = None
    to_city: str | None = None
    to_address: str | None = None
    goods_name: str | None = None
    weight_ton: Decimal | None = None
    volume_cbm: Decimal | None = None
    truck_type_required: str | None = None
    truck_length_required: str | None = None
    load_time: datetime | None = None
    remark: str | None = None


class CargoCreate(CargoBase):
    pass


class CargoUpdate(BaseModel):
    customer_id: int | None = None
    status: str | None = None
    from_city: str | None = None
    from_address: str | None = None
    to_city: str | None = None
    to_address: str | None = None
    goods_name: str | None = None
    weight_ton: Decimal | None = None
    volume_cbm: Decimal | None = None
    truck_type_required: str | None = None
    truck_length_required: str | None = None
    load_time: datetime | None = None
    remark: str | None = None


class CargoRead(CargoBase, TimestampedRead):
    id: int
    customer_name: str | None = None
    customer_phone: str | None = None
