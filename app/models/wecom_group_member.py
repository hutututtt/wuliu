from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class WeComGroupMember(TimestampMixin, Base):
    __tablename__ = "wecom_group_members"

    id: Mapped[int] = mapped_column(primary_key=True)
    roomid: Mapped[str] = mapped_column(
        String(128), ForeignKey("wecom_group_chats.roomid"), index=True
    )
    member_id: Mapped[str] = mapped_column(String(128), index=True)
    member_type: Mapped[str] = mapped_column(String(32), default="unknown", index=True)
    name: Mapped[str | None] = mapped_column(String(128))
    userid: Mapped[str | None] = mapped_column(String(128), index=True)
    external_userid: Mapped[str | None] = mapped_column(String(128), index=True)
    join_time: Mapped[datetime | None] = mapped_column(DateTime)
