from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _session_parser_health_item(metrics: dict[str, int]) -> ProjectHealthItem:
    pending_attachment_messages = metrics["pending_attachment_messages"]
    return _project_health_item(
        "session_parser",
        "聊天业务化",
        "ready" if metrics["ready_sessions"] or metrics["total_messages"] else "warning",
        "ok" if metrics["ready_sessions"] or metrics["total_messages"] else "warning",
        (
            f"业务会话：待落单 {metrics['ready_sessions']} 个，"
            f"收集中 {metrics['collecting_sessions']} 个。"
        ),
        next_step="继续补图片/OCR，让截图类消息也能进入业务 Session。"
        if pending_attachment_messages
        else "观察会话收集质量，补充常见话术词库。",
        priority=70,
    )
