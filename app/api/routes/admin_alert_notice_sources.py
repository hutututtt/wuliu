from sqlalchemy.orm import Session

from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_health_facades import _notice_queue_summary_facade
from app.api.routes.admin_models import AlertItem


def _append_notice_queue_alerts(db: Session, alerts: list[AlertItem]) -> None:
    notice_queue = _notice_queue_summary_facade(db)
    failed_notices = int((notice_queue.get("total") or {}).get("failed") or 0)
    blocked_notices = int((notice_queue.get("total") or {}).get("blocked") or 0)
    if failed_notices:
        alerts.append(
            _alert_item(
                "notice_failed",
                "通知发送失败",
                "critical",
                "通知队列",
                f"当前有 {failed_notices} 条匹配通知发送失败。",
                next_step="进入匹配调度的通知队列，查看失败原因；企微会话过期时可电话联系后标记人工已通知。",
                command="curl http://127.0.0.1:8000/api/admin/match-notices?status=failed",
                count=failed_notices,
            )
        )
    if blocked_notices:
        alerts.append(
            _alert_item(
                "notice_blocked",
                "通知受限",
                "warning",
                "通知队列",
                f"当前有 {blocked_notices} 条通知缺少企微身份或发送条件。",
                next_step="补客户 external_userid/open_kfid，或在电话确认后人工标记已通知。",
                count=blocked_notices,
            )
        )
