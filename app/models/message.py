from datetime import datetime

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class Message(TimestampMixin, Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), index=True)
    source: Mapped[str] = mapped_column(String(32), default="wecom_kf", index=True)
    external_msg_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    audit_seq: Mapped[int | None] = mapped_column(BigInteger, index=True)
    roomid: Mapped[str | None] = mapped_column(String(128), index=True)
    from_userid: Mapped[str | None] = mapped_column(String(128), index=True)
    tolist: Mapped[list[str] | None] = mapped_column(JSON)
    action: Mapped[str | None] = mapped_column(String(32), index=True)
    sender_type: Mapped[str] = mapped_column(String(32), default="customer")
    msg_type: Mapped[str] = mapped_column(String(32), default="text")
    content: Mapped[str | None] = mapped_column(Text)
    processed_content: Mapped[str | None] = mapped_column(Text)
    media_id: Mapped[str | None] = mapped_column(String(256))
    raw_payload: Mapped[dict | None] = mapped_column(JSON)
    classification: Mapped[str | None] = mapped_column(String(32), index=True)
    parsed_result: Mapped[dict | None] = mapped_column(JSON)
    parsing_meta: Mapped[dict | None] = mapped_column(JSON)
    training_label: Mapped[str | None] = mapped_column(String(32), index=True)
    training_note: Mapped[str | None] = mapped_column(Text)
    training_labeled_at: Mapped[datetime | None] = mapped_column(DateTime)

    customer = relationship("Customer", back_populates="messages")
