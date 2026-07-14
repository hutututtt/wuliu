from typing import Any

from app.api.routes.admin_match_dispatch_next_steps import _match_dispatch_next_steps
from app.api.routes.admin_match_dispatch_risks import _match_dispatch_risks
from app.api.routes.admin_match_dispatch_strengths import _match_dispatch_strengths
from app.api.routes.admin_match_dispatch_summary import _match_dispatch_summary
from app.models import MatchRecord


def _match_dispatch_advice(
    match: MatchRecord,
    action: dict[str, str | int],
    geo_quality: str,
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
    time_window: dict[str, Any],
    business_completeness: dict[str, Any],
) -> dict[str, Any]:
    details = match.details or {}
    customer_risk = details.get("customer_risk") or {}
    score = float(match.score or 0)
    strengths = _match_dispatch_strengths(
        score=score,
        pickup=pickup,
        destination=destination,
        route_alignment=route_alignment,
        detour=detour,
        time_window=time_window,
        customer_risk=customer_risk,
    )
    risks = _match_dispatch_risks(
        pickup=pickup,
        destination=destination,
        route_alignment=route_alignment,
        detour=detour,
        time_window=time_window,
        customer_risk=customer_risk,
        business_completeness=business_completeness,
    )
    next_steps = _match_dispatch_next_steps(
        action=action,
        geo_quality=geo_quality,
        time_window=time_window,
    )
    summary = _match_dispatch_summary(score, risks)

    return {
        "summary": summary,
        "strengths": strengths[:5],
        "risks": risks[:5],
        "next_steps": next_steps[:4],
    }
