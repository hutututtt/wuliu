from app.api.routes.admin_models import MapConfigCheckItem


def _map_config_item(
    key: str,
    label: str,
    status: str,
    detail: str,
    *,
    next_step: str | None = None,
) -> MapConfigCheckItem:
    return MapConfigCheckItem(
        key=key,
        label=label,
        status=status,
        tone="ok" if status == "ready" else "danger" if status == "missing" else "warning",
        detail=detail,
        next_step=next_step,
    )
