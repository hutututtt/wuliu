from typing import Any

from app.models import OperationLog


def _operation_log_list_order() -> tuple[Any]:
    return (OperationLog.id.desc(),)


def _operation_log_export_order() -> tuple[Any]:
    return (OperationLog.id.asc(),)
