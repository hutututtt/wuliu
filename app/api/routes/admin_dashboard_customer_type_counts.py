from typing import Any


def _customer_type_count_item(item: Any) -> dict[str, int | str]:
    return {
        "type": item.customer_type or "unknown",
        "count": int(item.total or 0),
    }
