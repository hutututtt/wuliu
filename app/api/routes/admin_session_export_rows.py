from app.api.routes.admin_utils import json_cell as _json_cell
from app.schemas.business_session import BusinessSessionRead

SESSION_EXPORT_HEADERS = [
    "ID",
    "客户ID",
    "客户",
    "客户电话",
    "类型",
    "状态",
    "完整度",
    "缺失字段",
    "建议追问",
    "状态数据",
    "最后消息",
    "创建时间",
    "更新时间",
]


def _session_export_row(item: BusinessSessionRead) -> list:
    return [
        item.id,
        item.customer_id,
        item.customer_name,
        item.customer_phone,
        item.session_type,
        item.status,
        item.completion_percent,
        "、".join(item.missing_fields),
        item.suggested_reply,
        _json_cell(item.state),
        item.last_message_content,
        item.created_at,
        item.updated_at,
    ]
