from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.routes.admin_alert_models import _alert_item
from app.api.routes.admin_constants import ATTACHMENT_MESSAGE_TYPES
from app.api.routes.admin_models import AlertItem
from app.models import Message


def _append_attachment_alerts(db: Session, alerts: list[AlertItem]) -> None:
    pending_attachments = db.scalar(
        select(func.count())
        .select_from(Message)
        .where(
            Message.msg_type.in_(ATTACHMENT_MESSAGE_TYPES),
            or_(Message.processed_content.is_(None), Message.processed_content == ""),
        )
    ) or 0
    if not pending_attachments:
        return
    alerts.append(
        _alert_item(
            "attachment_pending",
            "附件待识别",
            "warning",
            "消息管理",
            f"还有 {pending_attachments} 条语音/图片/文件消息未补录识别文本。",
            next_step="进入消息管理的待识别附件，预览后补录文本并自动重算业务会话。",
            count=int(pending_attachments),
        )
    )
