from typing import Any


def _missing_field_blocking_reasons(
    cargo_missing: list[str],
    vehicle_missing: list[str],
) -> list[str]:
    blocking_reasons = []
    if cargo_missing:
        blocking_reasons.append(f"货源缺{'、'.join(cargo_missing[:3])}")
    if vehicle_missing:
        blocking_reasons.append(f"车源缺{'、'.join(vehicle_missing[:3])}")
    return blocking_reasons


def _completion_reply_prompts(
    cargo_completion: dict[str, Any],
    cargo_missing: list[str],
    vehicle_completion: dict[str, Any],
    vehicle_missing: list[str],
) -> list[dict[str, Any]]:
    reply_prompts = []
    if cargo_missing:
        reply_prompts.append(
            {
                "target": "cargo",
                "label": "货主",
                "missing_fields": cargo_missing,
                "content": cargo_completion.get("suggested_reply"),
            }
        )
    if vehicle_missing:
        reply_prompts.append(
            {
                "target": "driver",
                "label": "司机",
                "missing_fields": vehicle_missing,
                "content": vehicle_completion.get("suggested_reply"),
            }
        )
    return [
        item for item in reply_prompts if str(item.get("content") or "").strip()
    ]


def _match_completion_payload(
    cargo_completion: dict[str, Any],
    vehicle_completion: dict[str, Any],
) -> dict[str, Any]:
    cargo_missing = list(cargo_completion.get("missing_fields") or [])
    vehicle_missing = list(vehicle_completion.get("missing_fields") or [])
    blocking_reasons = _missing_field_blocking_reasons(cargo_missing, vehicle_missing)
    return {
        "cargo": {
            "completion_percent": cargo_completion.get("completion_percent", 0),
            "is_complete": bool(cargo_completion.get("is_complete")),
            "missing_fields": cargo_missing,
            "suggested_reply": cargo_completion.get("suggested_reply"),
        },
        "vehicle": {
            "completion_percent": vehicle_completion.get("completion_percent", 0),
            "is_complete": bool(vehicle_completion.get("is_complete")),
            "missing_fields": vehicle_missing,
            "suggested_reply": vehicle_completion.get("suggested_reply"),
        },
        "ready_for_notice": not blocking_reasons,
        "blocking_reasons": blocking_reasons,
        "reply_prompts": _completion_reply_prompts(
            cargo_completion,
            cargo_missing,
            vehicle_completion,
            vehicle_missing,
        ),
    }
