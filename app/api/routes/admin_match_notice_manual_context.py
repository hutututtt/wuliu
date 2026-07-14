from fastapi import HTTPException

from app.models import Cargo, Customer, Driver, MatchRecord


def _manual_notice_target_customer(
    *,
    target: str,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
) -> Customer | None:
    return cargo_customer if target == "cargo" else driver_customer


def _manual_notice_target_customer_id(
    *,
    target: str,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
) -> int:
    target_customer = _manual_notice_target_customer(
        target=target,
        cargo_customer=cargo_customer,
        driver_customer=driver_customer,
    )
    if target_customer is None:
        raise HTTPException(status_code=400, detail="Target customer is missing")
    return target_customer.id


def _manual_notice_existing_content(match: MatchRecord, target: str) -> str:
    notice = ((match.details or {}).get("notices") or {}).get(target)
    if not isinstance(notice, dict):
        return ""
    return str(notice.get("content") or "").strip()


def _manual_notice_content(
    *,
    existing_content: str,
    current_content: str | None,
) -> str:
    return current_content or existing_content


def _manual_notice_content_context(
    *,
    target: str,
    cargo: Cargo | None,
    driver: Driver | None,
    match: MatchRecord,
    cargo_customer: Customer | None,
    driver_customer: Customer | None,
    build_match_notice,
) -> tuple[str, str, str]:
    existing_content = _manual_notice_existing_content(match, target)
    current_content = build_match_notice(
        target,
        cargo,
        driver,
        match,
        cargo_customer,
        driver_customer,
    )
    content = _manual_notice_content(
        existing_content=existing_content,
        current_content=current_content,
    )
    return content, existing_content, current_content
