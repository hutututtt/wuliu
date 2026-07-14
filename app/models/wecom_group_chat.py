from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class WeComGroupChat(TimestampMixin, Base):
    __tablename__ = "wecom_group_chats"

    id: Mapped[int] = mapped_column(primary_key=True)
    roomid: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(128))
    owner_userid: Mapped[str | None] = mapped_column(String(128), index=True)
    group_type: Mapped[str | None] = mapped_column(String(32), index=True)
    member_count: Mapped[int | None] = mapped_column(Integer)
    notice: Mapped[str | None] = mapped_column(Text)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
