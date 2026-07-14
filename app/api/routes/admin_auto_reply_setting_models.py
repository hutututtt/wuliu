from pydantic import BaseModel, Field


class AutoReplySettingRead(BaseModel):
    enabled: bool
    scan_interval_seconds: int
    service_window: str = ""
    service_timezone: str = "Asia/Shanghai"


class AutoReplySettingUpdate(BaseModel):
    enabled: bool
    service_window: str | None = Field(default=None, max_length=32)
    service_timezone: str | None = Field(default=None, max_length=64)
