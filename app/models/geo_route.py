from sqlalchemy import Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.mixins import TimestampMixin


class GeoRoute(TimestampMixin, Base):
    __tablename__ = "geo_routes"

    id: Mapped[int] = mapped_column(primary_key=True)
    route_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    origin_query: Mapped[str] = mapped_column(String(255), index=True)
    destination_query: Mapped[str] = mapped_column(String(255), index=True)
    distance_km: Mapped[float] = mapped_column(Numeric(10, 2))
    duration_minutes: Mapped[float | None] = mapped_column(Numeric(10, 2))
    source: Mapped[str] = mapped_column(String(32), default="estimated")
