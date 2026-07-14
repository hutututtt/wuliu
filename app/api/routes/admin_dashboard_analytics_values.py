def _dashboard_ratio_label(numerator: int, denominator: int) -> str:
    return f"{numerator}/{denominator}"


def _dashboard_response_label(replied: int, sent: int) -> str:
    return "待沉淀" if sent == 0 else _dashboard_ratio_label(replied, sent)
