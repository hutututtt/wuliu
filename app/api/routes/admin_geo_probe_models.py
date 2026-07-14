from pydantic import BaseModel, Field


class GeoProbeRequest(BaseModel):
    origin: str = Field(default="临汾", min_length=1, max_length=255)
    destination: str = Field(default="郑州", min_length=1, max_length=255)


class GeoProbeRead(BaseModel):
    amap_configured: bool
    provider: str
    origin: str
    destination: str
    origin_resolved: bool
    destination_resolved: bool
    origin_coordinate: dict[str, float] | None = None
    destination_coordinate: dict[str, float] | None = None
    origin_source: str | None = None
    destination_source: str | None = None
    distance_km: float | None = None
    straight_distance_km: float | None = None
    duration_minutes: float | None = None
    distance_source: str | None = None
    route_cached: bool = False
    ready_for_matching: bool
    message: str
