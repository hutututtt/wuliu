import json
from datetime import datetime


def json_cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def json_safe(value: object) -> object:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def change_set(entity: object, data: dict) -> dict[str, dict[str, object]]:
    changes: dict[str, dict[str, object]] = {}
    for key, value in data.items():
        old_value = getattr(entity, key, None)
        if old_value == value:
            continue
        changes[key] = {"old": json_safe(old_value), "new": json_safe(value)}
    return changes
