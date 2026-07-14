from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_card_builders import (
    _business_records_for_batch_message,
    _business_records_for_single_message,
)
from app.api.routes.admin_message_record_presenters import _parsed_value
from app.models import Message


def business_records_for_message(db: Session, message: Message) -> list[dict[str, Any]]:
    parsed = message.parsed_result or {}
    batch_items = parsed.get("batch_items")
    if isinstance(batch_items, list):
        return _business_records_for_batch_message(db, message, batch_items)
    return _business_records_for_single_message(db, message, parsed)
