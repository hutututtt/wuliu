from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_models import ProjectHealthRead
from app.api.routes.admin_project_health_inputs import _project_health_inputs
from app.api.routes.admin_project_health_items import _project_health_items
from app.api.routes.admin_project_health_presenters import (
    _project_health_item,
    _project_health_read,
)
from app.db.session import get_db

router = APIRouter()


def _build_project_health(db: Session) -> ProjectHealthRead:
    inputs = _project_health_inputs(db)
    items = _project_health_items(
        current_settings=inputs.current_settings,
        latest_sync=inputs.latest_sync,
        latest_audit_sync=inputs.latest_audit_sync,
        geo_status=inputs.geo_status,
        notice_queue=inputs.notice_queue,
        metrics=inputs.metrics,
    )
    return _project_health_read(items)


@router.get("/project-health", response_model=ProjectHealthRead)
def get_project_health(db: Session = Depends(get_db)) -> ProjectHealthRead:
    return _build_project_health(db)
