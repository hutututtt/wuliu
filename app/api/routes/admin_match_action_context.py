from dataclasses import dataclass
from typing import Any

from app.models import MatchRecord


@dataclass(frozen=True)
class _MatchActionContext:
    business_completeness: dict[str, Any]
    customer_risk: dict[str, Any]
    notice_statuses: set[str]
    notices: dict[str, Any]
    risk_verdict: Any
    time_verdict: Any
    time_window: dict[str, Any]


def _match_action_context(
    match: MatchRecord,
    *,
    business_completeness: dict[str, Any],
    target_notice_statuses: dict[str, str],
) -> _MatchActionContext:
    details = match.details or {}
    notices = details.get("notices") or {}
    notices = notices if isinstance(notices, dict) else {}
    customer_risk = details.get("customer_risk") or {}
    time_window = details.get("time") or {}
    return _MatchActionContext(
        business_completeness=business_completeness,
        customer_risk=customer_risk,
        notice_statuses=set(target_notice_statuses.values()),
        notices=notices,
        risk_verdict=customer_risk.get("verdict"),
        time_verdict=time_window.get("verdict"),
        time_window=time_window,
    )


def _match_business_blocking_reason_text(
    business_completeness: dict[str, Any],
) -> str:
    return "；".join(
        str(item)
        for item in business_completeness.get("blocking_reasons", [])
        if str(item).strip()
    )
