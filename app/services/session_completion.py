from typing import Any


def session_completion(session_type: str, state: dict[str, Any]) -> dict[str, Any]:
    if session_type == "driver":
        required = [
            (("from_city", "from_address", "current_city", "current_address"), "当前位置"),
            (("to_city", "to_address", "target_city", "target_address"), "去向"),
            (("truck_length",), "车长"),
            (("truck_type",), "车型"),
            (("date", "available_time"), "可装时间"),
        ]
    else:
        required = [
            (("from_city", "from_address"), "装货地"),
            (("to_city", "to_address"), "卸货地"),
            (("goods_name",), "货物名称"),
            (("weight_ton", "volume_cbm"), "重量/体积"),
            (("date", "load_time"), "装货时间"),
        ]

    missing = []
    completed = 0
    for keys, label in required:
        has_value = any(bool(state.get(key)) for key in keys)
        if has_value:
            completed += 1
        else:
            missing.append(label)

    completion_percent = round(completed / len(required) * 100)
    suggested_reply = None
    if missing:
        suggested_reply = _missing_reply(session_type, state, missing)
    return {
        "completion_percent": completion_percent,
        "missing_fields": missing,
        "suggested_reply": suggested_reply,
        "is_complete": not missing,
    }


def _missing_reply(session_type: str, state: dict[str, Any], missing: list[str]) -> str:
    missing_text = "、".join(missing[:3])
    if len(missing) > 3:
        missing_text = f"{missing_text}等信息"
    subject = _driver_subject(state) if session_type == "driver" else _cargo_subject(state)
    questions = _missing_questions(session_type, missing)
    return f"{subject}还差{missing_text}，麻烦补充一下：{questions}"


def _missing_questions(session_type: str, missing: list[str]) -> str:
    question_map = (
        {
            "当前位置": "车现在在哪个城市或位置？",
            "去向": "计划去哪里或能跑哪条方向？",
            "车长": "车长多少米？",
            "车型": "是什么车型？",
            "可装时间": "什么时候可装？",
        }
        if session_type == "driver"
        else {
            "装货地": "从哪里装货，城市或详细地址都可以？",
            "卸货地": "卸到哪里，城市或详细地址都可以？",
            "货物名称": "具体是什么货？",
            "重量/体积": "大概多少吨或多少方？",
            "装货时间": "什么时候装车？",
        }
    )
    questions = [question_map.get(field, f"{field}是什么？") for field in missing]
    return " ".join(questions)


def _cargo_subject(state: dict[str, Any]) -> str:
    route = _route_text(
        _first_value(state, "from_city", "from_address"),
        _first_value(state, "to_city", "to_address"),
    )
    goods = _first_value(state, "goods_name")
    amount = _amount_text(state.get("weight_ton"), "吨") or _amount_text(
        state.get("volume_cbm"), "方"
    )
    cargo_desc = "".join(item for item in [amount, goods] if item)
    if route and cargo_desc:
        return f"{route}这票{cargo_desc}"
    if route:
        return f"{route}这票"
    if cargo_desc:
        return f"这票{cargo_desc}"
    return "这票货源"


def _driver_subject(state: dict[str, Any]) -> str:
    route = _route_text(
        _first_value(state, "from_city", "current_city", "current_address"),
        _first_value(state, "to_city", "target_city", "target_address"),
    )
    plate = _first_value(state, "plate_number")
    vehicle_desc = "".join(
        item
        for item in [
            plate,
            _first_value(state, "truck_length"),
            _first_value(state, "truck_type"),
        ]
        if item
    )
    if route and vehicle_desc:
        return f"{route}{vehicle_desc}这辆车"
    if route:
        return f"{route}这辆车"
    if vehicle_desc:
        return f"{vehicle_desc}这辆车"
    return "这条车源"


def _route_text(origin: str | None, destination: str | None) -> str | None:
    if origin and destination:
        return f"{origin}到{destination}"
    if origin:
        return f"{origin}装车"
    if destination:
        return f"到{destination}"
    return None


def _first_value(state: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = state.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def _amount_text(value: Any, unit: str) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not text:
        return None
    return text if text.endswith(unit) else f"{text}{unit}"
