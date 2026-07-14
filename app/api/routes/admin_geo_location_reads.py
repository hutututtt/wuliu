from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cargo, GeoPoint, Vehicle
from app.services.geo_service import OFFLINE_POINTS


def _business_locations(db: Session) -> list[str]:
    cargo_locations = [
        value
        for row in db.execute(
            select(Cargo.from_city, Cargo.from_address, Cargo.to_city, Cargo.to_address)
        ).all()
        for value in row
        if value
    ]
    driver_locations = [
        value
        for row in db.execute(
            select(
                Vehicle.current_city,
                Vehicle.current_address,
                Vehicle.target_city,
                Vehicle.target_address,
            )
        ).all()
        for value in row
        if value
    ]
    return sorted(
        {
            str(location).strip()
            for location in cargo_locations + driver_locations
            if str(location).strip()
        }
    )


def _offline_point_for_normalized(normalized: str) -> tuple[float, float] | None:
    if normalized in OFFLINE_POINTS:
        return OFFLINE_POINTS[normalized]
    for city, point in OFFLINE_POINTS.items():
        if city in normalized or normalized in city:
            return point
    return None


def _geo_point_payload(point: GeoPoint | None) -> dict[str, float] | None:
    if point is None:
        return None
    return {
        "lng": round(float(point.longitude), 6),
        "lat": round(float(point.latitude), 6),
    }
