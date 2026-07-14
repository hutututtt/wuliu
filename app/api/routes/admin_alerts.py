from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_alert_collections import _alert_items
from app.api.routes.admin_alert_models import _alert_item, _alerts_read
from app.api.routes.admin_health_facades import _settings
from app.api.routes.admin_models import AlertsRead
from app.db.session import get_db

router = APIRouter()


def _build_alerts(db: Session) -> AlertsRead:
    current_settings = _settings()
    return _alerts_read(_alert_items(db, current_settings))


@router.get("/alerts", response_model=AlertsRead)
def get_alerts(db: Session = Depends(get_db)) -> AlertsRead:
    return _build_alerts(db)
