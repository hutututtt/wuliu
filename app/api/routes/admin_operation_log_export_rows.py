from app.api.routes.admin_utils import json_cell as _json_cell
from app.models import OperationLog

OPERATION_LOG_EXPORT_HEADERS = [
    "ID",
    "操作者",
    "动作",
    "对象类型",
    "对象ID",
    "摘要",
    "变更",
    "创建时间",
]


def _operation_log_export_row(item: OperationLog) -> list[object]:
    return [
        item.id,
        item.actor,
        item.action,
        item.entity_type,
        item.entity_id,
        item.summary,
        _json_cell(item.changes),
        item.created_at,
    ]
