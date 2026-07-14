from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import GeoPoint, GeoRoute


def _geo_point_items(
    db: Session,
    *,
    q: str | None,
    limit: int,
) -> list[GeoPoint]:
    stmt = select(GeoPoint)
    if q:
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(GeoPoint.query.like(keyword), GeoPoint.normalized_query.like(keyword))
        )
    return list(db.scalars(stmt.order_by(GeoPoint.updated_at.desc()).limit(limit)).all())


def _geo_route_items(
    db: Session,
    *,
    q: str | None,
    source: str | None,
    limit: int,
) -> list[GeoRoute]:
    stmt = select(GeoRoute)
    if q:
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                GeoRoute.route_key.like(keyword),
                GeoRoute.origin_query.like(keyword),
                GeoRoute.destination_query.like(keyword),
            )
        )
    if source:
        stmt = stmt.where(GeoRoute.source == source)
    return list(db.scalars(stmt.order_by(GeoRoute.updated_at.desc()).limit(limit)).all())
