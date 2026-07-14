from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class Cargo(TimestampMixin, Base):
    __tablename__ = "cargo"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="collecting", index=True)
    from_city: Mapped[str | None] = mapped_column(String(64), index=True)
    from_address: Mapped[str | None] = mapped_column(String(255))
    to_city: Mapped[str | None] = mapped_column(String(64), index=True)
    to_address: Mapped[str | None] = mapped_column(String(255))
    goods_name: Mapped[str | None] = mapped_column(String(128))
    weight_ton: Mapped[float | None] = mapped_column(Numeric(10, 2))
    volume_cbm: Mapped[float | None] = mapped_column(Numeric(10, 2))
    truck_type_required: Mapped[str | None] = mapped_column(String(64))
    truck_length_required: Mapped[str | None] = mapped_column(String(64))
    load_time: Mapped[datetime | None] = mapped_column(DateTime)
    remark: Mapped[str | None] = mapped_column(Text)

    # 关系
    customer = relationship("Customer", back_populates="cargo_items")
    match_records = relationship("MatchRecord", back_populates="cargo", cascade="all, delete-orphan")
