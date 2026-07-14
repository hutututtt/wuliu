from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class Vehicle(TimestampMixin, Base):
    """车辆信息（司机的一个车）"""
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), index=True)

    # 车辆基本信息
    plate_number: Mapped[str | None] = mapped_column(String(32), index=True)
    truck_type: Mapped[str | None] = mapped_column(String(64), index=True)
    truck_length: Mapped[str | None] = mapped_column(String(64))
    capacity_ton: Mapped[float | None] = mapped_column(Numeric(10, 2))

    # 实时位置信息
    current_city: Mapped[str | None] = mapped_column(String(64), index=True)
    current_address: Mapped[str | None] = mapped_column(String(255))
    target_city: Mapped[str | None] = mapped_column(String(64), index=True)
    target_address: Mapped[str | None] = mapped_column(String(255))

    # 状态：available(可接) / on_trip(运输中) / offline(离线)
    status: Mapped[str] = mapped_column(String(32), default="available", index=True)

    # 可用时间
    available_time: Mapped[datetime | None] = mapped_column(DateTime)

    # 备注
    remark: Mapped[str | None] = mapped_column(Text)

    # 关系
    driver = relationship("Driver", back_populates="vehicles")
    match_records = relationship("MatchRecord", back_populates="vehicle", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Vehicle(id={self.id}, plate_number={self.plate_number}, status={self.status})>"
