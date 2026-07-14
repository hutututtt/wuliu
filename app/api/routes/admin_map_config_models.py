from datetime import datetime

from pydantic import BaseModel


class MapConfigCheckItem(BaseModel):
    key: str
    label: str
    status: str
    tone: str
    detail: str
    next_step: str | None = None


class MapProductionConfigRead(BaseModel):
    generated_at: datetime
    status: str
    ready_count: int
    warning_count: int
    missing_count: int
    public_base_url: str | None = None
    request_host: str | None = None
    callback_url: str
    amap_web_key_configured: bool
    amap_js_key_configured: bool
    amap_security_js_code_configured: bool
    js_domain_hint: str
    items: list[MapConfigCheckItem]
