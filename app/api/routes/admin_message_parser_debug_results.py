from typing import Any

from app.api.routes.admin_models import MessageParseDebugRead


def _message_parse_debug_read(
    *,
    text: str,
    customer_id: int | None,
    customer_name: str | None,
    classification: str,
    parsed_result: dict[str, Any],
    ai_configured: bool,
    context_session_count: int,
) -> MessageParseDebugRead:
    return MessageParseDebugRead(
        text=text,
        customer_id=customer_id,
        customer_name=customer_name,
        classification=classification,
        parsed_result=parsed_result,
        ai_configured=ai_configured,
        context_session_count=context_session_count,
    )
