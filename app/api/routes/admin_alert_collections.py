from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_alert_sources import (
    _append_all_clear_alert,
    _append_attachment_alerts,
    _append_geo_alerts,
    _append_notice_queue_alerts,
    _append_runtime_alerts,
    _append_security_alerts,
    _append_wecom_config_alerts,
)
from app.api.routes.admin_models import AlertItem


def _alert_items(db: Session, current_settings: Any) -> list[AlertItem]:
    alerts: list[AlertItem] = []
    _append_runtime_alerts(db, alerts)
    _append_security_alerts(current_settings, alerts)
    _append_wecom_config_alerts(current_settings, alerts)
    _append_notice_queue_alerts(db, alerts)
    _append_attachment_alerts(db, alerts)
    _append_geo_alerts(db, alerts)
    _append_all_clear_alert(alerts)
    return alerts
