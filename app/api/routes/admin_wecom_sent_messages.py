from typing import Any

from app.models import Customer, Message


def _wecom_sent_text_message(
    customer: Customer,
    content: str,
    result: dict[str, Any],
    *,
    message_classification: str,
) -> Message:
    return Message(
        customer_id=customer.id,
        source="wecom_kf",
        external_msg_id=result.get("msgid"),
        sender_type="staff",
        msg_type="text",
        content=content,
        raw_payload=result,
        classification=message_classification,
        parsed_result={},
    )
