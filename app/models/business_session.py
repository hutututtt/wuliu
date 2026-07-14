from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class BusinessSession(TimestampMixin, Base):
    __tablename__ = "business_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    session_type: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), default="collecting", index=True)
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    last_message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"))
