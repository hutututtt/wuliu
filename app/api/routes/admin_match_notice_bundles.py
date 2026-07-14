import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_models import MatchNoticeBundleRead, MatchNoticeDraftItem
from app.api.routes.admin_match_notice_bundle_results import _match_notice_bundle_read
from app.api.routes.admin_notice_helpers import (
    build_match_notice as _build_match_notice,
    mark_match_notice as _mark_match_notice,
    match_notice_context as _match_notice_context,
)
from app.models import Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _build_notice_bundle(db: Session, match_id: int) -> MatchNoticeBundleRead:
    match, cargo, driver, cargo_customer, driver_customer = _admin_attr(
        "_match_notice_context", _match_notice_context
    )(db, match_id)
    vehicle = match.vehicle or db.get(_admin_attr("Vehicle", Vehicle), match.vehicle_id)
    items: list[MatchNoticeDraftItem] = []
    for target, customer in (("cargo", cargo_customer), ("driver", driver_customer)):
        ready, block_reason = _admin_attr("_match_notice_target_readiness", None)(
            match,
            cargo,
            vehicle,
            driver,
            customer,
            target,
            db=db,
            recheck_current_match=True,
        )
        customer_id = customer.id if customer else None
        if not ready:
            items.append(
                MatchNoticeDraftItem(
                    target=target,
                    customer_id=customer_id,
                    ready=False,
                    block_reason=block_reason or "资料不完整",
                )
            )
            continue
        content = _admin_attr("_build_match_notice", _build_match_notice)(
            target,
            cargo,
            driver,
            match,
            cargo_customer,
            driver_customer,
        )
        _admin_attr("_mark_match_notice", _mark_match_notice)(
            db, match.id, target, "drafted", content
        )
        items.append(
            MatchNoticeDraftItem(
                target=target,
                customer_id=customer_id,
                ready=True,
                content=content,
            )
        )
    return _match_notice_bundle_read(match_id=match.id, notices=items)
