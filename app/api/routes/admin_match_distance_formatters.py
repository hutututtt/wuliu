from typing import Any


def _format_km(value: Any) -> str:
    if value is None:
        return ""
    return f"{float(value):g}km"


def _format_money(value: Any) -> str:
    if value is None:
        return ""
    return f"{float(value):g}元"
