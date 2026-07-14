import re

MIN_RECOMMEND_SCORE = 45
PICKUP_NEAR_KM = 80
PICKUP_ACCEPTABLE_KM = 180
DESTINATION_NEAR_KM = 120
DESTINATION_ACCEPTABLE_KM = 300
ROUTE_PASS_NEAR_KM = 80
ROUTE_PASS_ACCEPTABLE_KM = 180
DETOUR_NEAR_KM = 80
DETOUR_ACCEPTABLE_KM = 180
DETOUR_MAX_RATIO = 0.35
TIME_EXACT_WINDOW_HOURS = 1.5
TIME_FLEXIBLE_WINDOW_HOURS = 2
TIME_ACCEPTABLE_LATE_HOURS = 8
TIME_ACCEPTABLE_EARLY_HOURS = 12
REEVALUATE_MATCH_STATUSES = ("recommended",)
ACTIVE_MATCH_STATUSES = ("recommended", "confirmed")
AUTO_REACTIVATE_CLOSE_REASON_MARKERS = (
    "推荐拦截",
    "推荐失效",
    "车辆不可用",
    "通知前复核：推荐拦截",
    "通知前复核：推荐失效",
)
GENERIC_TRUCK_TYPE_WORDS = {"车", "货车", "车辆", "车型", "多车"}
TRUCK_TYPE_GROUPS: dict[str, set[str]] = {
    "box": {"厢车", "箱车", "厢货", "箱货", "厢式", "箱式", "厢式车", "箱货车"},
    "side_wall": {"高栏", "高栏车", "栏板", "栏板车", "高低栏"},
    "low_side": {"低栏", "低栏车"},
    "flatbed": {"平板", "平板车", "板车"},
    "lowbed": {"低板", "低板车", "低平板", "爬梯"},
    "refrigerated": {"冷藏", "冷藏车"},
    "wing": {"飞翼", "飞翼车"},
    "tanker": {"罐车"},
    "small_van": {"小面", "微面", "小面包", "面包车"},
    "semi": {"半挂", "半挂车"},
}


def truck_type_match(
    required: str | None, vehicle_type: str | None
) -> tuple[bool | None, set[str], set[str]]:
    required_text = normalize_truck_type(required)
    vehicle_text = normalize_truck_type(vehicle_type)
    required_tags = truck_type_tags(required_text)
    vehicle_tags = truck_type_tags(vehicle_text)
    if not required_text or not vehicle_text:
        return None, required_tags, vehicle_tags

    known_required = required_tags - {"generic"}
    known_vehicle = vehicle_tags - {"generic"}
    if known_required and known_vehicle:
        return bool(known_required & known_vehicle), required_tags, vehicle_tags
    if "generic" in required_tags or "generic" in vehicle_tags:
        return None, required_tags, vehicle_tags
    if required_text in vehicle_text or vehicle_text in required_text:
        return True, required_tags, vehicle_tags
    return None, required_tags, vehicle_tags


def normalize_truck_type(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[\s,，、/\\|;；:：()（）\\-]+", "", value.lower())


def truck_type_tags(normalized_value: str) -> set[str]:
    if not normalized_value:
        return set()
    tags: set[str] = set()
    has_lowbed_marker = any(lowbed in normalized_value for lowbed in ("低板", "低平板"))
    for group, aliases in TRUCK_TYPE_GROUPS.items():
        for alias in aliases:
            normalized_alias = normalize_truck_type(alias)
            if group == "flatbed" and has_lowbed_marker:
                continue
            if normalized_alias and normalized_alias in normalized_value:
                tags.add(group)
                break
    if not tags and normalized_value in GENERIC_TRUCK_TYPE_WORDS:
        tags.add("generic")
    return tags
