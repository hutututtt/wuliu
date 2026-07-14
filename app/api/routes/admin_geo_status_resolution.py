from sqlalchemy.orm import Session

from app.services.geo_service import GeoService


def _geo_resolution_counts(
    db: Session,
    locations: list[str],
) -> tuple[int, list[str]]:
    geo = GeoService(db)
    unresolved: list[str] = []
    resolved = 0
    for location in locations:
        if geo.geocode(location, allow_remote=False):
            resolved += 1
        else:
            unresolved.append(location)
    return resolved, unresolved
