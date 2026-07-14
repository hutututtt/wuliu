from typing import Any


def _match_summary_labels(
    pickup: dict[str, Any],
    destination: dict[str, Any],
    route_alignment: dict[str, Any],
    detour: dict[str, Any],
    time_window: dict[str, Any],
) -> list[str]:
    pickup_distance = pickup.get("distance_km")
    destination_distance = destination.get("distance_km")
    route_off = destination.get("route_off_km")
    bearing_delta = route_alignment.get("bearing_delta_degree")
    detour_km = detour.get("detour_km")
    detour_ratio = detour.get("detour_ratio")
    time_delta = time_window.get("delta_hours")

    labels: list[str] = []
    if pickup_distance is not None:
        labels.append(f"装货{pickup_distance:g}km")
    if route_off is not None and destination.get("verdict") in {
        "route_near",
        "route_acceptable",
    }:
        labels.append(f"顺路偏离{route_off:g}km")
    elif destination_distance is not None:
        labels.append(f"卸货{destination_distance:g}km")
    if bearing_delta is not None:
        labels.append(f"方向偏差{bearing_delta:g}度")
    if detour_km is not None:
        if detour_ratio is not None:
            labels.append(f"绕行{detour_km:g}km/+{round(float(detour_ratio) * 100):g}%")
        else:
            labels.append(f"绕行{detour_km:g}km")
    if time_delta is not None:
        if float(time_delta) <= 0:
            labels.append(f"可提前{abs(float(time_delta)):g}小时")
        else:
            labels.append(f"晚到{float(time_delta):g}小时")
    return labels
