from typing import Any

from app.api.routes.admin_message_record_values import _parsed_value


def _business_record_detail_fields(
    merged: dict[str, Any],
    *,
    route: str,
    route_from: str,
    route_to: str,
) -> tuple[str, str, str, str, str, str, list[str]]:
    plate = _parsed_value(merged, "plate_number")
    goods = _parsed_value(merged, "goods_name")
    reason = _parsed_value(merged, "reason")
    truck_type = _parsed_value(merged, "truck_type") or _parsed_value(merged, "truck_type_required")
    truck_length = _parsed_value(merged, "truck_length") or _parsed_value(merged, "truck_length_required")
    weight = (
        _parsed_value(merged, "weight_ton")
        or _parsed_value(merged, "capacity_ton")
        or _parsed_value(merged, "volume_cbm")
    )
    from_address = _parsed_value(merged, "from_address") or _parsed_value(merged, "current_address")
    to_address = _parsed_value(merged, "to_address") or _parsed_value(merged, "target_address")
    details = [
        item
        for item in [
            plate if plate and route else "",
            from_address if from_address and from_address != route_from else "",
            to_address if to_address and to_address != route_to else "",
            goods,
            truck_type,
            truck_length,
            f"{weight}吨" if weight else "",
            _parsed_value(merged, "date")
            or _parsed_value(merged, "load_time")
            or _parsed_value(merged, "available_time")
            or _parsed_value(merged, "relative_day"),
        ]
        if item
    ]
    return plate, goods, reason, truck_type, truck_length, weight, details
