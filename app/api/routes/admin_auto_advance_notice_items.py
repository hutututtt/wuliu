from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.api.routes.admin_models import MatchNoticeSendItem
from app.models import Cargo, MatchRecord, Vehicle


def _auto_advance_notice_draft_items(
    db: Session,
    *,
    match_limit: int,
    admin_attr: Callable[[str, Any], Any],
) -> list[MatchNoticeSendItem]:
    draft_items: list[MatchNoticeSendItem] = []
    matches = db.scalars(
        select(MatchRecord)
        .where(MatchRecord.status == "recommended")
        .order_by(MatchRecord.updated_at.desc(), MatchRecord.id.desc())
        .limit(match_limit)
    ).all()
    for match in matches:
        cargo = db.get(Cargo, match.cargo_id)
        vehicle = db.get(Vehicle, match.vehicle_id)
        driver = vehicle.driver if vehicle else None
        if cargo is None or driver is None:
            continue
        if cargo.status not in ACTIVE_CARGO_STATUSES:
            continue
        if match.status == "recommended" and vehicle.status != "available":
            continue
        if not admin_attr("_match_auto_notice_ready", lambda _match: False)(match):
            continue
        notices = (match.details or {}).get("notices") or {}
        for target in ["cargo", "driver"]:
            notice = notices.get(target) if isinstance(notices, dict) else None
            notice = notice if isinstance(notice, dict) else None
            if admin_attr(
                "_match_notice_has_auto_draft_guard", lambda *_args, **_kwargs: True
            )(notice):
                continue
            draft_items.append(MatchNoticeSendItem(match_id=match.id, target=target))
    return draft_items
