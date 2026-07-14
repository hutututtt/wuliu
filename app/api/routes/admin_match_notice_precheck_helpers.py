from typing import Any

from app.models import Cargo, Driver, MatchRecord


def _recommendation_hard_block_reason(details: dict[str, Any]) -> str:
    gates = details.get("recommendation_gates") or {}
    reasons = [
        str(item).strip()
        for item in gates.get("hard_block_reasons", [])
        if str(item).strip()
    ]
    return "、".join(reasons) or "关键条件不满足"


def _notice_block_follow_up_customer_id(
    cargo: Cargo | None,
    driver: Driver | None,
    target: str,
) -> int | None:
    if target == "cargo" and cargo is not None:
        return cargo.customer_id
    if target == "driver" and driver is not None:
        return driver.customer_id
    return None


def _notice_block_follow_up_should_close(match: MatchRecord, ready: bool) -> bool:
    return ready or match.status in {"confirmed", "completed", "rejected", "superseded"}
