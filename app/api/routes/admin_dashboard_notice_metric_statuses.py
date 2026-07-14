_DASHBOARD_COUNTED_NOTICE_STATUSES = frozenset(
    {
        "blocked",
        "drafted",
        "failed",
        "manual_sent",
        "sent",
        "unnotified",
    }
)


def _dashboard_notice_metric_status(status_value: str) -> str:
    return "unnotified" if status_value == "stale" else status_value


def _dashboard_notice_status_counted(status_value: str) -> bool:
    return status_value in _DASHBOARD_COUNTED_NOTICE_STATUSES
