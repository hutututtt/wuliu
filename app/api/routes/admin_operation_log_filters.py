from sqlalchemy import or_

from app.models import OperationLog


def _operation_log_entity_type_condition(entity_type: str | None):
    if not entity_type:
        return None
    return OperationLog.entity_type == entity_type


def _operation_log_action_condition(action: str | None):
    if not action:
        return None
    return OperationLog.action == action


def _operation_log_search_condition(q: str | None):
    if not q:
        return None
    keyword = f"%{q.strip()}%"
    return or_(
        OperationLog.summary.like(keyword),
        OperationLog.actor.like(keyword),
        OperationLog.action.like(keyword),
        OperationLog.entity_type.like(keyword),
    )
