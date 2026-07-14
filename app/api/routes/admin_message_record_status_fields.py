from typing import Any

from app.api.routes.admin_message_record_values import _parsed_value


def _status_business_record_details(
    merged: dict[str, Any],
    details: list[str],
    normalized_class: str,
) -> list[str]:
    status_details = [
        "已确认" if _parsed_value(merged, "confirmed").lower() == "true" else "",
        "已拒绝" if _parsed_value(merged, "rejected").lower() == "true" else "",
        "已取消" if _parsed_value(merged, "cancelled").lower() == "true" else "",
        "已完成" if _parsed_value(merged, "completed").lower() == "true" else "",
        *details,
    ]
    return [item for item in status_details if item] or [normalized_class]
