from sqlalchemy.orm import Session

from app.api.routes.admin_message_pending_replies import _pending_reply_customer_ids
from app.models import Message


def _apply_message_reply_only_filter(stmt, *, reply_only: bool, db: Session):
    if not reply_only:
        return stmt
    pending_customer_ids = _pending_reply_customer_ids(db)
    if not pending_customer_ids:
        return stmt.where(Message.id == -1)
    return stmt.where(Message.customer_id.in_(pending_customer_ids))
