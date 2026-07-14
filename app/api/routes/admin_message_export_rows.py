from app.api.routes.admin_utils import json_cell as _json_cell
from app.models import Customer, Message

MESSAGE_EXPORT_HEADERS = [
    "ID",
    "客户ID",
    "客户名称",
    "客户电话",
    "来源",
    "发送方",
    "类型",
    "内容",
    "分类",
    "训练标注",
    "训练备注",
    "解析结果",
    "创建时间",
]


def _message_export_row(item: Message, customers: dict[int, Customer]) -> list:
    customer = customers.get(item.customer_id) if item.customer_id else None
    return [
        item.id,
        item.customer_id,
        customer.name if customer else None,
        customer.phone if customer else None,
        item.source,
        item.sender_type,
        item.msg_type,
        item.content,
        item.classification,
        item.training_label,
        item.training_note,
        _json_cell(item.parsed_result),
        item.created_at,
    ]
