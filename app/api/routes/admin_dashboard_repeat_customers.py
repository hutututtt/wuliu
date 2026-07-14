from typing import Any


def _repeat_customer_count(customer_activity: list[Any]) -> int:
    return sum(
        1
        for item in customer_activity
        if int(item.cargo_count or 0) + int(item.driver_count or 0) >= 2
    )
