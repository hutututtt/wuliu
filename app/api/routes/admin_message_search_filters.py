from sqlalchemy import or_

from app.api.routes.admin_utils import search_terms as _search_terms
from app.models import Customer, Message


def _apply_message_classification_filter(stmt, classification: str | None):
    if not classification:
        return stmt
    if classification == "unclassified":
        return stmt.where(or_(Message.classification.is_(None), Message.classification == ""))
    return stmt.where(Message.classification == classification)


def _apply_message_search_filter(stmt, q: str | None):
    if not q:
        return stmt
    for term in _search_terms(q):
        keyword = f"%{term}%"
        stmt = stmt.where(
            or_(
                Message.content.like(keyword),
                Message.processed_content.like(keyword),
                Message.msg_type.like(keyword),
                Message.classification.like(keyword),
                Message.source.like(keyword),
                Message.sender_type.like(keyword),
                Message.external_msg_id.like(keyword),
                Customer.name.like(keyword),
                Customer.phone.like(keyword),
                Customer.wecom_external_userid.like(keyword),
            )
        )
    return stmt
