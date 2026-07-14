from sqlalchemy import Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class GeoPoint(TimestampMixin, Base):
    __tablename__ = "geo_points"

    id: Mapped[int] = mapped_column(primary_key=True)
    query: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    normalized_query: Mapped[str] = mapped_column(String(255), index=True)
    longitude: Mapped[float] = mapped_column(Numeric(10, 6))
    latitude: Mapped[float] = mapped_column(Numeric(10, 6))
    source: Mapped[str] = mapped_column(String(32), default="offline")
