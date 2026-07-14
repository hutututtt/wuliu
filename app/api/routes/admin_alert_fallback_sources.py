from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_models import AlertItem


def _append_all_clear_alert(alerts: list[AlertItem]) -> None:
    if alerts:
        return
    alerts.append(
        _alert_item(
            "all_clear",
            "暂无生产告警",
            "info",
            "系统",
            "当前未发现需要立即处理的运行或业务异常。",
            next_step="继续保持 Celery Worker、企微同步和通知队列巡检。",
        )
    )
