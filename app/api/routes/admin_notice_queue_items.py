from datetime import datetime

from app.api.routes.admin_models import MatchNoticeQueueItem
from app.api.routes.admin_utils import number_text
from app.models import Cargo, Customer, Driver, MatchRecord


def notice_queue_item(
    match: MatchRecord,
    target: str,
    cargo: Cargo,
    driver: Driver,
    customer: Customer | None,
    status_value: str,
    content: str | None = None,
    block_reason: str | None = None,
    notice: dict | None = None,
    updated_at: datetime | None = None,
) -> MatchNoticeQueueItem:
    matched_vehicle = match.vehicle
    cargo_route = f"{cargo.from_city or '-'} → {cargo.to_city or '-'}"
    cargo_items = [
        cargo.goods_name,
        f"{number_text(cargo.weight_ton)}吨" if cargo.weight_ton else None,
        f"{number_text(cargo.volume_cbm)}方" if cargo.volume_cbm else None,
    ]
    cargo_summary = " ".join(str(item) for item in cargo_items if item) or "货物待确认"
    driver_summary = " ".join(
        str(item)
        for item in [
            driver.driver_name,
            driver.phone,
            matched_vehicle.truck_length if matched_vehicle else driver.truck_length,
            matched_vehicle.truck_type if matched_vehicle else driver.truck_type,
            matched_vehicle.plate_number if matched_vehicle else driver.plate_number,
        ]
        if item
    ) or "车辆待确认"
    return MatchNoticeQueueItem(
        match_id=match.id,
        match_status=match.status,
        target=target,
        status=status_value,
        customer_id=customer.id if customer else None,
        customer_name=customer.name if customer else None,
        customer_phone=customer.phone if customer else None,
        content=content,
        block_reason=block_reason,
        manual=bool((notice or {}).get("manual")),
        manual_note=(notice or {}).get("manual_note"),
        manual_sent_at=(notice or {}).get("manual_sent_at"),
        last_error=(notice or {}).get("last_error"),
        last_failed_at=(notice or {}).get("last_failed_at"),
        cargo_route=cargo_route,
        cargo_summary=cargo_summary,
        driver_summary=driver_summary,
        updated_at=updated_at or match.updated_at,
    )
