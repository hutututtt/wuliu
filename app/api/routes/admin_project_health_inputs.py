from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_health_facades import (
    _get_geo_status_facade,
    _notice_queue_summary_facade,
    _settings,
)
from app.api.routes.admin_project_health_metrics import _project_health_metrics
from app.services.wecom_audit_store import load_latest_audit_sync
from app.services.wecom_sync_store import load_latest_kf_sync


@dataclass(frozen=True)
class _ProjectHealthInputs:
    current_settings: Any
    latest_sync: dict[str, Any]
    latest_audit_sync: dict[str, Any]
    geo_status: dict[str, Any]
    notice_queue: dict[str, Any]
    metrics: dict[str, int]


def _project_health_inputs(db: Session) -> _ProjectHealthInputs:
    return _ProjectHealthInputs(
        current_settings=_settings(),
        latest_sync=load_latest_kf_sync(),
        latest_audit_sync=load_latest_audit_sync(),
        geo_status=_get_geo_status_facade(db),
        notice_queue=_notice_queue_summary_facade(db),
        metrics=_project_health_metrics(db),
    )
