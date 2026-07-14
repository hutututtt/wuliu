from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, String, Text, event, select
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, object_session, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin
from app.models.vehicle import Vehicle


class MatchRecord(TimestampMixin, Base):
    __tablename__ = "match_records"

    def __init__(self, **kwargs):
        driver_id = kwargs.pop("driver_id", None)
        super().__init__(**kwargs)
        if driver_id is not None:
            self.driver_id = driver_id

    id: Mapped[int] = mapped_column(primary_key=True)
    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargo.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)

    # 推荐信息
    score: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    reason: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSON)

    # 状态流转
    status: Mapped[str] = mapped_column(
        String(32),
        default="recommended",
        index=True
        # recommended(推荐) → notified(已通知) →
        # confirmed(已确认) → superseded(已被更新/人工关闭) /
        # rejected(拒绝) / completed(完成)
    )

    # 时间戳
    recommended_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)

    # 后台关闭信息
    closed_by: Mapped[str | None] = mapped_column(String(128))
    close_reason: Mapped[str | None] = mapped_column(String(255))

    # 关系
    cargo = relationship("Cargo", back_populates="match_records")
    vehicle = relationship("Vehicle", back_populates="match_records")

    @hybrid_property
    def driver_id(self) -> int | None:
        return self.vehicle.driver_id if self.vehicle else None

    @driver_id.setter
    def driver_id(self, value: int | None) -> None:
        if value is None:
            self.vehicle = None
            self.vehicle_id = None
            self._legacy_driver_id = None
            return
        if self.vehicle and self.vehicle.driver_id == value:
            self.vehicle_id = self.vehicle.id
            return
        session = object_session(self)
        if session:
            vehicle = _latest_vehicle_for_driver(session, value)
            if vehicle:
                self.vehicle = vehicle
                return
        self.vehicle = None
        self.vehicle_id = None
        self._legacy_driver_id = value

    @driver_id.expression
    def driver_id(cls):
        return select(Vehicle.driver_id).where(Vehicle.id == cls.vehicle_id).scalar_subquery()

    def __repr__(self):
        return f"<MatchRecord(id={self.id}, cargo_id={self.cargo_id}, vehicle_id={self.vehicle_id}, status={self.status})>"


def _latest_vehicle_for_driver(session, driver_id: int) -> Vehicle | None:
    return session.scalar(
        select(Vehicle)
        .where(Vehicle.driver_id == driver_id)
        .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        .limit(1)
    )


@event.listens_for(MatchRecord, "before_insert")
@event.listens_for(MatchRecord, "before_update")
def _resolve_legacy_driver_id(mapper, connection, target: MatchRecord) -> None:
    driver_id = getattr(target, "_legacy_driver_id", None)
    if not driver_id or target.vehicle_id:
        return
    vehicle_id = connection.scalar(
        select(Vehicle.id)
        .where(Vehicle.driver_id == driver_id)
        .order_by(Vehicle.updated_at.desc(), Vehicle.id.desc())
        .limit(1)
    )
    if vehicle_id is None:
        result = connection.execute(
            Vehicle.__table__.insert().values(driver_id=driver_id, status="available")
        )
        vehicle_id = result.inserted_primary_key[0]
    target.vehicle_id = vehicle_id
