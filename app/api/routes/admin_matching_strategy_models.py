from pydantic import BaseModel


class MatchingStrategyRead(BaseModel):
    mode: str
    provider: str
    distance_mode: str
    decision: str
    need_geo: bool
    selected_provider: str
    selected_provider_reason: str
    free_quota_summary: str
    min_recommend_score: int
    pickup_near_km: int
    pickup_acceptable_km: int
    destination_near_km: int
    destination_acceptable_km: int
    route_pass_near_km: int
    route_pass_acceptable_km: int
    detour_near_km: int
    detour_acceptable_km: int
    detour_max_ratio: float
    amap_configured: bool
    route_cache_count: int
    free_quota_note: str
    cost_controls: list[str]
    matching_factors: list[dict[str, str]]
    rollout_steps: list[str]
    docs: list[dict[str, str]]
    notes: list[str]
    implementation_status: list[dict[str, str]]
