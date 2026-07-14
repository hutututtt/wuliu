from typing import Any

from app.api.routes.admin_match_formatters import (
    _format_km,
    _time_advice_text,
)


def _match_dispatch_strengths(
    *,
    score: float,
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
    time_window: dict[str, Any],
    customer_risk: dict[str, Any],
) -> list[str]:
    strengths: list[str] = []

    pickup_verdict = pickup.get("verdict")
    destination_verdict = destination.get("verdict")
    route_verdict = route_alignment.get("verdict")
    detour_verdict = detour.get("verdict")
    time_verdict = time_window.get("verdict")

    if pickup_verdict in {"exact", "near", "acceptable"}:
        pickup_distance = pickup.get("distance_km")
        strengths.append(
            "装货地匹配"
            if pickup_verdict == "exact"
            else f"装货地距离可接受{_format_km(pickup_distance)}"
        )

    if destination_verdict in {"exact", "near", "route_near", "route_acceptable"}:
        if destination_verdict in {"route_near", "route_acceptable"}:
            strengths.append(f"司机路线顺路经过卸货地{_format_km(destination.get('route_off_km'))}")
        else:
            strengths.append("卸货方向匹配")

    if route_verdict in {"same_direction", "similar_direction"}:
        strengths.append("路线方向一致")

    if detour_verdict in {"low", "acceptable"}:
        strengths.append(f"绕行成本可控{_format_km(detour.get('detour_km'))}")

    if time_verdict in {"match", "flexible"}:
        strengths.append(_time_advice_text(time_window))

    if customer_risk.get("verdict") == "trusted":
        strengths.append("客户信用较好")

    return strengths
