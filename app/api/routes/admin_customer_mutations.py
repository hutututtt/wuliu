from sqlalchemy.orm.attributes import flag_modified

from app.models import Customer


def _customer_create_data(data: dict[str, object]) -> dict[str, object]:
    data = dict(data)
    data["source_channel"] = data.get("source_channel") or "manual"
    return data


def _apply_customer_update_data(customer: Customer, data: dict[str, object]) -> None:
    for key, value in data.items():
        setattr(customer, key, value)
        if key in {"tags", "common_routes"}:
            flag_modified(customer, key)
