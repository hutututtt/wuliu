FOLLOW_UP_EXPORT_HEADERS = [
    "ID",
    "客户ID",
    "客户",
    "客户电话",
    "状态",
    "类型",
    "标题",
    "内容",
    "跟进时间",
    "完成时间",
    "创建时间",
    "更新时间",
]


def _follow_up_export_row(item) -> list:
    return [
        item.id,
        item.customer_id,
        item.customer_name,
        item.customer_phone,
        item.status,
        item.follow_type,
        item.title,
        item.content,
        item.due_at,
        item.completed_at,
        item.created_at,
        item.updated_at,
    ]
