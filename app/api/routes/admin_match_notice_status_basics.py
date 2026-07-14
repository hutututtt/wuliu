from typing import Any

from sqlalchemy import func, or_

from app.models import MatchRecord
from app.schemas.match import MatchRecordRead


def _combined_notice_state(target_statuses: set[str]) -> str:
    delivered_statuses = {"sent", "manual_sent"}
    if "blocked" in target_statuses:
        return "blocked"
    if "stale" in target_statuses:
        if target_statuses & delivered_statuses:
            return "partial_sent"
        return "unnotified"
    if target_statuses and target_statuses <= delivered_statuses:
        return "sent"
    if target_statuses & delivered_statuses:
        return "partial_sent"
    if "drafted" in target_statuses:
        return "drafted"
    return "unnotified"


def _match_notice_status_prefilter(status_filter: str | None):
    if status_filter not in {"drafted", "failed", "sent"}:
        return None
    cargo_status = func.json_extract(MatchRecord.details, "$.notices.cargo.status")
    driver_status = func.json_extract(MatchRecord.details, "$.notices.driver.status")
    if status_filter == "drafted":
        return or_(cargo_status == "drafted", driver_status == "drafted")
    if status_filter == "failed":
        return or_(
            cargo_status == "failed",
            driver_status == "failed",
            func.json_extract(MatchRecord.details, "$.notices.cargo.last_error").is_not(None),
            func.json_extract(MatchRecord.details, "$.notices.driver.last_error").is_not(None),
            func.json_extract(MatchRecord.details, "$.notices.cargo.last_error_code").is_not(None),
            func.json_extract(MatchRecord.details, "$.notices.driver.last_error_code").is_not(None),
            func.json_extract(MatchRecord.details, "$.notices.cargo.last_failed_at").is_not(None),
            func.json_extract(MatchRecord.details, "$.notices.driver.last_failed_at").is_not(None),
        )
    return or_(
        cargo_status.in_(["sent", "manual_sent"]),
        driver_status.in_(["sent", "manual_sent"]),
    )


def _match_notice_failed(notice: dict[str, Any]) -> bool:
    return bool(
        notice.get("status") == "failed"
        or notice.get("last_error")
        or notice.get("last_error_code")
        or notice.get("last_failed_at")
    )


def _match_notice_display_status(notice: dict[str, Any] | None) -> str | None:
    if not isinstance(notice, dict):
        return None
    if _match_notice_failed(notice):
        return "failed"
    status_value = notice.get("status")
    return str(status_value) if status_value else None


def _match_notice_block_summary(item: MatchRecordRead) -> str:
    reasons = []
    if item.cargo_notice_block_reason:
        reasons.append(f"货主：{item.cargo_notice_block_reason}")
    if item.driver_notice_block_reason:
        reasons.append(f"司机：{item.driver_notice_block_reason}")
    return "；".join(reasons)


def _match_risk_state(match: MatchRecord) -> str:
    customer_risk = ((match.details or {}).get("customer_risk") or {})
    return customer_risk.get("verdict") or "neutral"
