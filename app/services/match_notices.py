from datetime import UTC, datetime
from typing import Any
import hashlib
import re

from sqlalchemy.orm import Session

from app.models import Cargo, Customer, Driver, MatchRecord
from app.services.number_utils import number_text


def build_match_notice(
    target: str,
    cargo: Cargo,
    driver: Driver,
    match: MatchRecord,
    cargo_customer: Customer | None = None,
    driver_customer: Customer | None = None,
) -> str:
    matched_vehicle = match.vehicle
    route = f"{cargo.from_city or '待确认'}到{cargo.to_city or '待确认'}"
    cargo_items = [
        cargo.goods_name,
        f"{number_text(cargo.weight_ton)}吨" if cargo.weight_ton else None,
        f"{number_text(cargo.volume_cbm)}方" if cargo.volume_cbm else None,
    ]
    cargo_text = " ".join(str(item) for item in cargo_items if item)
    load_time = f"{cargo.load_time:%Y-%m-%d %H:%M}" if cargo.load_time else None
    if target == "cargo":
        driver_name = driver.driver_name or (driver_customer.name if driver_customer else None)
        driver_phone = driver.phone or (driver_customer.phone if driver_customer else None)
        vehicle_text = " ".join(
            item
            for item in [
                matched_vehicle.truck_length if matched_vehicle else driver.truck_length,
                matched_vehicle.truck_type if matched_vehicle else driver.truck_type,
                matched_vehicle.plate_number if matched_vehicle else driver.plate_number,
            ]
            if item
        )
        driver_text = " ".join(item for item in [driver_name, driver_phone] if item)
        parts = [
            f"已为您匹配到车辆：{vehicle_text or '车辆信息待确认'}",
            f"司机{driver_text}" if driver_text else "司机信息待确认",
            f"货物：{cargo_text}" if cargo_text else None,
            f"装货时间：{load_time}" if load_time else None,
            f"线路：{route}",
            "请确认是否安排。",
        ]
        return "，".join(part for part in parts if part)

    cargo_owner_name = cargo_customer.name if cargo_customer else None
    cargo_owner_phone = cargo_customer.phone if cargo_customer else None
    parts = [
        f"给您推荐一票货：{route}",
        f"货物：{cargo_text}" if cargo_text else "货物信息待确认",
        f"装货时间：{load_time}" if load_time else None,
        f"货主{cargo_owner_name}" if cargo_owner_name else None,
        f"联系电话{cargo_owner_phone}" if cargo_owner_phone else None,
        "能否承运请确认。",
    ]
    return "，".join(part for part in parts if part)


def match_notice_fingerprint(content: str | None) -> str | None:
    text = re.sub(r"\s+", "", str(content or "").strip())
    if not text:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def legacy_match_notice_fingerprint(content: str | None) -> str | None:
    text = str(content or "").strip()
    if not text:
        return None
    looks_like_system_notice = (
        ("给您推荐一票货：" in text and "能否承运请确认" in text)
        or ("已为您匹配到车辆：" in text and "请确认是否安排" in text)
    )
    if not looks_like_system_notice:
        return None
    return match_notice_fingerprint(text)


def mark_match_notice(
    db: Session,
    match_id: int,
    target: str,
    status_value: str,
    content: str,
    message_id: int | None = None,
    meta: dict[str, Any] | None = None,
) -> MatchRecord | None:
    match = db.get(MatchRecord, match_id)
    if match is None or target not in {"cargo", "driver"}:
        return None
    details = dict(match.details or {})
    notices = dict(details.get("notices") or {})
    existing = notices.get(target)
    payload = dict(existing) if isinstance(existing, dict) else {}
    payload.update(
        {
            "status": status_value,
            "content": content,
            "content_fingerprint": match_notice_fingerprint(content),
            "updated_at": datetime.now(UTC).isoformat(),
        }
    )
    if status_value in {"drafted", "sent"}:
        for key in ("last_error", "last_error_code", "last_failed_at", "failure_follow_up_id"):
            payload.pop(key, None)
    if status_value == "drafted":
        for key in ("message_id", "manual", "manual_note", "manual_sent_at", "sent_at"):
            payload.pop(key, None)
    elif status_value == "sent" and not (meta or {}).get("manual"):
        for key in ("manual", "manual_note", "manual_sent_at"):
            payload.pop(key, None)
    if message_id is not None:
        payload["message_id"] = message_id
    if meta:
        payload.update(meta)
    notices[target] = payload
    details["notices"] = notices
    match.details = details
    return match
