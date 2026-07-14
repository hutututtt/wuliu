from app.api.routes.admin_models import MatchNoticeQueueItem

MATCH_NOTICE_EXPORT_HEADERS = [
    "匹配ID",
    "匹配状态",
    "对象",
    "通知状态",
    "客户ID",
    "客户",
    "客户电话",
    "线路",
    "货物",
    "车辆",
    "内容",
    "受限原因",
    "发送失败原因",
    "发送失败时间",
    "人工通知",
    "人工备注",
    "人工通知时间",
    "更新时间",
]


def _match_notice_export_row(item: MatchNoticeQueueItem) -> list[object]:
    return [
        item.match_id,
        item.match_status,
        "货主" if item.target == "cargo" else "司机",
        item.status,
        item.customer_id,
        item.customer_name,
        item.customer_phone,
        item.cargo_route,
        item.cargo_summary,
        item.driver_summary,
        item.content,
        item.block_reason,
        item.last_error,
        item.last_failed_at,
        "是" if item.manual else "否",
        item.manual_note,
        item.manual_sent_at,
        item.updated_at,
    ]
