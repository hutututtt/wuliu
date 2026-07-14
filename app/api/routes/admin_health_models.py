from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import TimestampedRead


class RuntimeHealthItem(BaseModel):
    key: str
    title: str
    status: str
    tone: str
    summary: str
    detail: str | None = None
    next_step: str | None = None
    command: str | None = None
    checked_at: datetime
    latency_ms: int | None = None


class RuntimeHealthRead(BaseModel):
    generated_at: datetime
    status: str
    ready_count: int
    warning_count: int
    down_count: int
    items: list[RuntimeHealthItem]


class AlertItem(BaseModel):
    key: str
    title: str
    severity: str
    tone: str
    source: str
    summary: str
    detail: str | None = None
    next_step: str | None = None
    command: str | None = None
    count: int = 1
    created_at: datetime


class AlertsRead(BaseModel):
    generated_at: datetime
    status: str
    critical_count: int
    warning_count: int
    info_count: int
    items: list[AlertItem]


class ProjectHealthItem(BaseModel):
    key: str
    title: str
    status: str
    tone: str
    summary: str
    next_step: str | None = None
    priority: int = 0


class ProjectHealthRead(BaseModel):
    generated_at: datetime
    completion_score: int
    ready_count: int
    warning_count: int
    missing_count: int
    items: list[ProjectHealthItem]
    next_actions: list[ProjectHealthItem]


class OperationLogRead(TimestampedRead):
    id: int
    actor: str
    action: str
    entity_type: str
    entity_id: int | None
    summary: str
    changes: dict | None
