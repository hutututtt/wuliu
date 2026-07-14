from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _notice_health_item(
    *,
    total_notice_queue: dict[str, Any],
    metrics: dict[str, int],
    notice_failure_count: int,
) -> ProjectHealthItem:
    notice_ready = (
        not total_notice_queue.get("blocked")
        and not notice_failure_count
        and not metrics["open_reply_failures"]
    )
    return _project_health_item(
        "notices",
        "通知闭环",
        "ready" if notice_ready else "warning",
        "ok" if notice_ready else "warning",
        (
            f"通知队列：草稿 {total_notice_queue.get('drafted', 0)}，受限 "
            f"{total_notice_queue.get('blocked', 0)}，发送失败 {notice_failure_count}，"
            f"待处理 {metrics['open_reply_failures']}。"
        ),
        next_step=None
        if notice_ready
        else "优先补客户企微 ID/open_kfid，失败通知可人工标记或等客户重新发消息。",
        priority=75,
    )
