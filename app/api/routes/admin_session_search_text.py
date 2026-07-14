import json

from app.schemas.business_session import BusinessSessionRead


def _session_search_text(item: BusinessSessionRead) -> str:
    values = [
        item.customer_name,
        item.customer_phone,
        item.session_type,
        item.status,
        item.last_message_content,
        item.suggested_reply,
        " ".join(item.missing_fields or []),
        json.dumps(item.state or {}, ensure_ascii=False),
    ]
    return " ".join(str(value) for value in values if value)
