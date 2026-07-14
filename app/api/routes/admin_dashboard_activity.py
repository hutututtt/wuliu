from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_activity_results import _dashboard_sync_error
from app.models import Customer, Message


def _dashboard_since() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)


def _dashboard_recent_activity(db: Session, latest_sync: dict[str, Any]) -> dict[str, Any]:
    return {
        "message_at": db.scalar(select(func.max(Message.created_at))),
        "customer_at": db.scalar(select(func.max(Customer.updated_at))),
        "wecom_sync_at": latest_sync.get("updated_at"),
        "wecom_sync_status": latest_sync.get("status"),
        "wecom_sync_error": _dashboard_sync_error(latest_sync),
    }
