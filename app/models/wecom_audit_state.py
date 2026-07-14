from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class WeComAuditState(TimestampMixin, Base):
    __tablename__ = "wecom_audit_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    cursor_key: Mapped[str] = mapped_column(String(64), unique=True, default="default")
    last_seq: Mapped[int] = mapped_column(BigInteger, default=0)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
