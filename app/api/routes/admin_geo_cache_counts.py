from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GeoPoint, GeoRoute


def _geo_cache_counts(db: Session) -> tuple[int, int]:
    cached_points = db.scalar(select(func.count()).select_from(GeoPoint)) or 0
    cached_routes = db.scalar(select(func.count()).select_from(GeoRoute)) or 0
    return int(cached_points), int(cached_routes)
