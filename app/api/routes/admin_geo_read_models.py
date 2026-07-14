from pydantic import BaseModel, Field

from app.schemas.common import TimestampedRead


class GeoPointRead(BaseModel):
    id: int
    query: str
    normalized_query: str
    longitude: float
    latitude: float
    source: str


class GeoRouteRead(TimestampedRead):
    id: int
    route_key: str
    origin_query: str
    destination_query: str
    distance_km: float
    duration_minutes: float | None
    source: str


class MissingGeoLocationRead(BaseModel):
    location: str
    count: int
    match_count: int
    match_ids: list[int]
    resolved: bool
    source: str | None = None
    longitude: float | None = None
    latitude: float | None = None
    latest_match_id: int | None = None
    latest_match_reason: str | None = None


class GeoSyncResult(BaseModel):
    attempted: int
    resolved: int
    unresolved: int
    routes_cached: int = 0
    created_matches: int = 0
    updated_matches: int = 0


class GeoPointUpsert(BaseModel):
    query: str = Field(min_length=1, max_length=255)
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)


class GeoRouteCalculate(BaseModel):
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
