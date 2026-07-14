from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_json_utils import json_safe
from app.api.routes.admin_operation_log_filters import (
    _operation_log_action_condition,
    _operation_log_entity_type_condition,
    _operation_log_search_condition,
)
from app.models import OperationLog


def log_operation(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: int | None,
    summary: str,
    changes: dict | None = None,
    actor: str = "admin",
) -> None:
    db.add(
        OperationLog(
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            changes=json_safe(changes or {}),
        )
    )


def operation_log_stmt(
    *,
    entity_type: str | None = None,
    action: str | None = None,
    q: str | None = None,
):
    stmt = select(OperationLog)
    for condition in (
        _operation_log_entity_type_condition(entity_type),
        _operation_log_action_condition(action),
        _operation_log_search_condition(q),
    ):
        if condition is not None:
            stmt = stmt.where(condition)
    return stmt
