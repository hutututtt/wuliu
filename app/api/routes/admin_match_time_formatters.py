from typing import Any


def _time_advice_text(time_window: dict[str, Any]) -> str:
    verdict = time_window.get("verdict")
    delta = time_window.get("delta_hours")
    if verdict == "match":
        return "时间匹配" if delta is None else f"时间匹配，差{abs(float(delta)):g}小时"
    if verdict == "flexible":
        return f"时间可协调，晚{float(delta):g}小时" if delta is not None else "时间可协调"
    if verdict == "early":
        return f"司机提前{abs(float(delta)):g}小时，需确认能否等待" if delta is not None else "司机可装时间偏早"
    if verdict == "too_early":
        return f"司机提前{abs(float(delta)):g}小时，需重新确认档期" if delta is not None else "司机可装时间过早"
    if verdict == "late":
        return f"司机晚到{float(delta):g}小时" if delta is not None else "司机可装时间偏晚"
    if verdict == "conflict":
        return f"时间冲突，司机晚{float(delta):g}小时" if delta is not None else "时间冲突"
    if verdict == "cargo_missing":
        return "装货时间待补"
    if verdict == "driver_missing":
        return "司机可装时间待确认"
    return "时间待确认"


def _time_verdict_label(value: Any) -> str:
    return {
        "match": "时间匹配",
        "flexible": "时间可协调",
        "early": "司机提前",
        "too_early": "司机过早",
        "late": "司机晚到",
        "conflict": "时间冲突",
        "cargo_missing": "装货时间待补",
        "driver_missing": "司机可装时间待确认",
        "missing": "时间待补",
    }.get(str(value or ""), str(value or ""))
