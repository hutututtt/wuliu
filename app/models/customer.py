from sqlalchemy import JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_type: Mapped[str] = mapped_column(String(32), default="unknown", index=True)
    name: Mapped[str | None] = mapped_column(String(128))
    phone: Mapped[str | None] = mapped_column(String(32), index=True)
    wecom_external_userid: Mapped[str | None] = mapped_column(String(128), unique=True)
    wecom_open_kfid: Mapped[str | None] = mapped_column(String(128), index=True)
    wecom_unionid: Mapped[str | None] = mapped_column(String(128), index=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512))
    gender: Mapped[str | None] = mapped_column(String(16))
    source_channel: Mapped[str | None] = mapped_column(String(64))
    credit_level: Mapped[str | None] = mapped_column(String(32))
    tags: Mapped[list[str] | None] = mapped_column(JSON)
    common_routes: Mapped[list[dict] | None] = mapped_column(JSON)
    remark: Mapped[str | None] = mapped_column(Text)

    messages = relationship("Message", back_populates="customer")
    cargo_items = relationship("Cargo", back_populates="customer")
    drivers = relationship("Driver", back_populates="customer")
    follow_ups = relationship("FollowUp", back_populates="customer")
