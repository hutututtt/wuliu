from decimal import Decimal


def number_text(value: object) -> str:
    if isinstance(value, Decimal):
        return format(value, "f").rstrip("0").rstrip(".")
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.2f}".rstrip("0").rstrip(".")
