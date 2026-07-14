import sys
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_models import CustomerSummaryRead
from app.api.routes.admin_customer_summary_queries import (
    _customer_open_follow_ups,
    _customer_recent_matches,
)
from app.api.routes.admin_customer_summary_records import _customer_summary_records
from app.api.routes.admin_customer_summary_results import _customer_summary_read
from app.api.routes.admin_customer_summary_stats import _customer_summary_stats
from app.api.routes.admin_readers import (
    cargo_read_rows as _cargo_read_rows,
    driver_read_rows as _driver_read_rows,
    message_read_rows as _message_read_rows,
)
from app.db.session import get_db
from app.models import Customer, MatchRecord

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_read_facade(db: Session, match: MatchRecord):
    return _admin_attr("_match_read", lambda _session, item: item)(db, match)


def _sync_notice_block_follow_ups_facade(
    db: Session,
    matches: list[MatchRecord] | None = None,
) -> None:
    sync = _admin_attr("_sync_notice_block_follow_ups", lambda _session, _items=None: None)
    return sync(db, matches)


@router.get("/customers/{customer_id}/summary", response_model=CustomerSummaryRead)
def get_customer_summary(customer_id: int, db: Session = Depends(get_db)) -> CustomerSummaryRead:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    records = _customer_summary_records(db, customer_id)
    _sync_notice_block_follow_ups_facade(db, records.all_related_matches)
    open_follow_ups = [
        _admin_attr("_follow_up_read", lambda _session, item: item)(db, item)
        for item in _customer_open_follow_ups(db, customer_id)
    ]

    matches = _customer_recent_matches(db, customer_id)
    all_matches = list(records.all_related_matches)
    return _customer_summary_read(
        customer_id=customer_id,
        stats=_customer_summary_stats(
            db,
            customer_id,
            recent_messages=records.recent_messages,
            cargo_items=records.cargo_items,
            drivers=records.drivers,
            sessions=records.sessions,
            matches=matches,
            all_matches=all_matches,
            open_follow_ups=open_follow_ups,
        ),
        recent_messages=_message_read_rows(db, records.recent_messages),
        cargo=_cargo_read_rows(db, records.cargo_items),
        drivers=_driver_read_rows(db, records.drivers),
        sessions=records.sessions,
        matches=[_match_read_facade(db, item) for item in matches],
        open_follow_ups=open_follow_ups,
    )
