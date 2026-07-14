from typing import Any

from app.api.routes.admin_match_formatters import (
    _format_km,
    _time_advice_text,
)


def _match_dispatch_risks(
    *,
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
    time_window: dict[str, Any],
    customer_risk: dict[str, Any],
    business_completeness: dict[str, Any],
) -> list[str]:
    risks: list[str] = []

    pickup_verdict = pickup.get("verdict")
    destination_verdict = destination.get("verdict")
    route_verdict = route_alignment.get("verdict")
    detour_verdict = detour.get("verdict")
    time_verdict = time_window.get("verdict")

    if pickup_verdict in {"far", "unresolved", "missing"}:
        risks.append("装货地需要确认")

    if destination_verdict in {"far", "unresolved", "missing", "cargo_missing", "driver_missing"}:
        risks.append("卸货方向或司机去向需要补充")

    if route_verdict == "opposite":
        risks.append("路线方向相反")

    if detour_verdict in {"medium", "high"}:
        risks.append(f"绕行偏高{_format_km(detour.get('detour_km'))}")

    if time_verdict in {"early", "too_early", "late", "conflict"}:
        risks.append(_time_advice_text(time_window))
    elif time_verdict in {"cargo_missing", "driver_missing"}:
        risks.append("装车或可装时间待补")

    if customer_risk.get("verdict") == "risk":
        risks.append("客户信用或标签存在风险")

    blocking_reasons = [
        str(item)
        for item in business_completeness.get("blocking_reasons", [])
        if str(item).strip()
    ]
    if blocking_reasons:
        risks.append(f"资料未收齐：{'；'.join(blocking_reasons[:2])}")

    return risks
