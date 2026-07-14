from sqlalchemy.orm import Session

from app.api.routes.admin_models import RuntimeHealthItem
from app.api.routes.admin_runtime_health_auth_items import _admin_auth_health_item
from app.api.routes.admin_runtime_health_infra_items import (
    _celery_backend_health_item,
    _celery_broker_health_item,
    _database_health_item,
    _redis_health_item,
)
from app.api.routes.admin_runtime_health_wecom_items import (
    _wecom_audit_health_item,
    _wecom_sync_health_item,
)
from app.api.routes.admin_runtime_checks import (
    _celery_worker_health_item,
)


def _runtime_health_items(
    db: Session,
    latest_sync: dict,
    latest_audit_sync: dict,
) -> list[RuntimeHealthItem]:
    return [
        _database_health_item(db),
        _redis_health_item(),
        _celery_broker_health_item(),
        _celery_backend_health_item(),
        _celery_worker_health_item(),
        _wecom_sync_health_item(latest_sync),
        _wecom_audit_health_item(latest_audit_sync),
        _admin_auth_health_item(),
    ]
