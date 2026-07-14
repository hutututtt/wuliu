from sqlalchemy.orm import Session

from app.api.routes.admin_operation_log_ordering import (
    _operation_log_export_order,
    _operation_log_list_order,
)
from app.api.routes.admin_operation_log_utils import operation_log_stmt as _operation_log_stmt
from app.models import OperationLog


def _operation_log_list_items(
    db: Session,
    *,
    entity_type: str | None,
    action: str | None,
    q: str | None,
    limit: int,
) -> list[OperationLog]:
    stmt = _operation_log_stmt(entity_type=entity_type, action=action, q=q)
    return list(db.scalars(stmt.order_by(*_operation_log_list_order()).limit(limit)).all())


def _operation_log_export_items(
    db: Session,
    *,
    entity_type: str | None,
    action: str | None,
    q: str | None,
) -> list[OperationLog]:
    stmt = _operation_log_stmt(entity_type=entity_type, action=action, q=q)
    return list(db.scalars(stmt.order_by(*_operation_log_export_order())).all())
