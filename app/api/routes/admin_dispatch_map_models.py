from datetime import datetime

from pydantic import BaseModel, Field


class DispatchMapPoint(BaseModel):
    id: str
    role: str
    entity_type: str
    entity_id: int
    customer_id: int | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    title: str
    subtitle: str | None = None
    location: str
    longitude: float
    latitude: float
    source: str
    status: str | None = None
    updated_at: datetime | None = None
    meta: dict[str, object] = Field(default_factory=dict)


class DispatchMapLine(BaseModel):
    id: str
    match_id: int
    kind: str
    from_point_id: str
    to_point_id: str
    coordinates: list[dict[str, float]]
    title: str
    subtitle: str | None = None
    status: str
    score: float
    action_key: str | None = None
    action_label: str | None = None
    tone: str
    updated_at: datetime | None = None


class DispatchMapRead(BaseModel):
    amap_js_key_configured: bool
    amap_js_key: str | None = None
    amap_security_js_code_configured: bool
    amap_security_js_code: str | None = None
    mode: str = "matches"
    generated_at: datetime
    points: list[DispatchMapPoint]
    lines: list[DispatchMapLine]
    stats: dict[str, int]
    warnings: list[str] = Field(default_factory=list)
