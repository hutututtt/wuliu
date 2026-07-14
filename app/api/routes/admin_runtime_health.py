from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.admin_models import RuntimeHealthItem, RuntimeHealthRead
from app.api.routes.admin_runtime_health_items import _runtime_health_items
from app.api.routes.admin_runtime_health_results import _runtime_health_read
from app.api.routes.admin_runtime_health_sync_sources import _latest_runtime_health_syncs
from app.db.session import get_db

router = APIRouter()


def _build_runtime_health(db: Session) -> RuntimeHealthRead:
    latest_sync, latest_audit_sync = _latest_runtime_health_syncs()
    items: list[RuntimeHealthItem] = _runtime_health_items(db, latest_sync, latest_audit_sync)
    return _runtime_health_read(items)


@router.get("/runtime-health", response_model=RuntimeHealthRead)
def get_runtime_health(db: Session = Depends(get_db)) -> RuntimeHealthRead:
    return _build_runtime_health(db)
