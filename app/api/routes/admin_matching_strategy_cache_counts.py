from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GeoPoint, GeoRoute


def _matching_strategy_cache_counts(db: Session) -> tuple[int, int]:
    route_cache_count = db.scalar(select(func.count()).select_from(GeoRoute)) or 0
    cached_points = db.scalar(select(func.count()).select_from(GeoPoint)) or 0
    return int(route_cache_count), int(cached_points)
