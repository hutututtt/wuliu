from sqlalchemy.orm import Session

from app.models import BusinessSession, Customer, Message
from app.services.session_completion import session_completion


def _session_read_payload(db: Session, session: BusinessSession) -> dict:
    customer = db.get(Customer, session.customer_id)
    message = db.get(Message, session.last_message_id) if session.last_message_id else None
    completion = session_completion(session.session_type, session.state or {})
    return {
        "id": session.id,
        "customer_id": session.customer_id,
        "session_type": session.session_type,
        "status": session.status,
        "state": session.state or {},
        "last_message_id": session.last_message_id,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "customer_name": customer.name if customer else None,
        "customer_phone": customer.phone if customer else None,
        "last_message_content": message.content if message else None,
        "completion_percent": completion["completion_percent"],
        "missing_fields": completion["missing_fields"],
        "suggested_reply": completion["suggested_reply"],
    }
