from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_message_record_batch_sessions import _batch_sessions_by_index
from app.api.routes.admin_message_record_entities import _entity_summary
from app.api.routes.admin_message_record_presenters import _business_record_from_parsed
from app.api.routes.admin_message_record_sessions import _message_bound_session
from app.models import Message


def _business_records_for_batch_message(
    db: Session,
    message: Message,
    batch_items: list[Any],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    sessions_by_index = _batch_sessions_by_index(db, message)
    for batch_item in batch_items:
        if not isinstance(batch_item, dict):
            continue
        classification = str(batch_item.get("classification") or message.classification or "")
        record = batch_item.get("parsed_result") if isinstance(batch_item.get("parsed_result"), dict) else batch_item
        item_index = None
        if isinstance(record, dict):
            item_index = record.get("_batch_item_index")
        if item_index is None:
            item_index = len(records) + 1
        session = sessions_by_index.get(str(item_index))
        built = _business_record_from_parsed(
            classification,
            record,
            session=session,
            entity=_entity_summary(db, session),
        )
        if built:
            records.append(built)
    return records


def _business_records_for_single_message(
    db: Session,
    message: Message,
    parsed: dict[str, Any],
) -> list[dict[str, Any]]:
    session = _message_bound_session(db, message)
    entity = _entity_summary(db, session)
    built = _business_record_from_parsed(
        str(message.classification or ""),
        parsed,
        session=session,
        entity=entity,
    )
    return [built] if built else []
