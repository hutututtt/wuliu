from app.api.routes.admin_utils import json_cell as _json_cell
from app.schemas.customer import CustomerRead

CUSTOMER_EXPORT_HEADERS = [
    "ID",
    "类型",
    "姓名",
    "手机号",
    "企微客户ID",
    "企微客服账号",
    "来源",
    "信用等级",
    "标签",
    "待回复",
    "最新消息时间",
    "最新消息发送方",
    "最新消息",
    "备注",
    "创建时间",
    "更新时间",
]


def _customer_export_row(item: CustomerRead) -> list:
    return [
        item.id,
        item.customer_type,
        item.name,
        item.phone,
        item.wecom_external_userid,
        item.wecom_open_kfid,
        item.source_channel,
        item.credit_level,
        _json_cell(item.tags),
        "是" if item.needs_reply else "否",
        item.latest_message_at,
        item.latest_message_sender_type,
        item.latest_message_content,
        item.remark,
        item.created_at,
        item.updated_at,
    ]
