from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _attachments_health_item(metrics: dict[str, int]) -> ProjectHealthItem:
    pending_attachment_messages = metrics["pending_attachment_messages"]
    return _project_health_item(
        "attachments",
        "语音图片处理",
        "ready" if not pending_attachment_messages else "warning",
        "ok" if not pending_attachment_messages else "warning",
        (
            f"媒体消息 {metrics['non_text_messages']} 条，待补录 {pending_attachment_messages} 条；"
            f"已自动使用企微语音识别 {metrics['recognized_voice_messages']} 条，"
            "图片/视频/文件仍支持预览和人工补录。"
        ),
        next_step=None
        if not pending_attachment_messages
        else "下一步接入图片/OCR，把司机定位截图、货源截图自动转成结构化信息。",
        priority=88,
    )
