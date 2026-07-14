from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GeoPoint


def _cached_geo_points_by_query(db: Session) -> dict[str, GeoPoint]:
    return {
        point.normalized_query: point
        for point in db.scalars(select(GeoPoint)).all()
        if point.normalized_query
    }
