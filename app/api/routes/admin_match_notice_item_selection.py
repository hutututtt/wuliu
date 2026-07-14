from collections.abc import Callable, Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_models import (
    MatchNoticeAutoDraftRequest,
    MatchNoticeSendItem,
)
from app.models import Cargo, Customer, MatchRecord, Vehicle


def _unique_notice_send_items(
    items: Iterable[MatchNoticeSendItem],
) -> list[MatchNoticeSendItem]:
    unique_items: list[MatchNoticeSendItem] = []
    seen: set[tuple[int, str]] = set()
    for item in items:
        key = (item.match_id, item.target)
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(item)
    return unique_items


def _auto_draft_notice_items(
    db: Session,
    payload: MatchNoticeAutoDraftRequest,
    admin_attr: Callable[[str, Any], Any],
) -> list[MatchNoticeSendItem]:
    matches = db.scalars(
        select(MatchRecord)
        .where(MatchRecord.status == "recommended")
        .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
        .limit(payload.limit)
    ).all()
    items: list[MatchNoticeSendItem] = []
    for match in matches:
        if not admin_attr("_match_auto_notice_ready", lambda _match: False)(match):
            continue
        cargo = db.get(admin_attr("Cargo", Cargo), match.cargo_id)
        vehicle = db.get(admin_attr("Vehicle", Vehicle), match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        if cargo is None or driver is None:
            continue
        cargo_customer = (
            db.get(admin_attr("Customer", Customer), cargo.customer_id)
            if cargo.customer_id
            else None
        )
        driver_customer = (
            db.get(admin_attr("Customer", Customer), driver.customer_id)
            if driver.customer_id
            else None
        )
        notices = (match.details or {}).get("notices") or {}
        targets = [payload.target] if payload.target else ["cargo", "driver"]
        for target in targets:
            if target not in {"cargo", "driver"}:
                continue
            notice = notices.get(target) if isinstance(notices, dict) else None
            notice = notice if isinstance(notice, dict) else None
            customer = cargo_customer if target == "cargo" else driver_customer
            ready, _ = admin_attr("_match_notice_target_readiness", None)(
                match,
                cargo,
                vehicle,
                driver,
                customer,
                target,
                db=db,
            )
            if admin_attr("_match_notice_has_auto_draft_guard", None)(
                notice,
                ready=ready,
                match=match,
                cargo=cargo,
                driver=driver,
                cargo_customer=cargo_customer,
                driver_customer=driver_customer,
                target=target,
            ):
                continue
            items.append(MatchNoticeSendItem(match_id=match.id, target=target))
    return items
