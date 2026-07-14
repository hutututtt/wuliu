import sys
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_models import MessageParseDebugRead, MessageParseDebugRequest
from app.api.routes.admin_message_parser_debug_results import _message_parse_debug_read
from app.core.config import settings
from app.db.session import get_db
from app.models import BusinessSession, Customer
from app.services.contextual_understanding import ContextualUnderstandingService

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.post("/message-parser/debug", response_model=MessageParseDebugRead)
def debug_message_parser(
    payload: MessageParseDebugRequest,
    db: Session = Depends(get_db),
) -> MessageParseDebugRead:
    customer = db.get(Customer, payload.customer_id) if payload.customer_id else None
    if payload.customer_id and customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    service_cls = _admin_attr("ContextualUnderstandingService", ContextualUnderstandingService)
    service = service_cls(db)
    result = service.understand(payload.customer_id, payload.text)
    context_session_count = 0
    if payload.customer_id:
        context_session_count = (
            db.scalar(
                select(func.count())
                .select_from(BusinessSession)
                .where(BusinessSession.customer_id == payload.customer_id)
            )
            or 0
        )
    settings_obj = _admin_attr("settings", settings)
    return _message_parse_debug_read(
        text=payload.text,
        customer_id=payload.customer_id,
        customer_name=customer.name if customer else None,
        classification=result.classification,
        parsed_result=result.parsed_result,
        ai_configured=bool(
            settings_obj.ai_api_key
            and settings_obj.ai_provider.lower() not in {"", "mock", "none"}
        ),
        context_session_count=context_session_count,
    )
