import sys
from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_followups import follow_up_read as _follow_up_read
from app.api.routes.admin_geo import _map_provider_plan
from app.api.routes.admin_messages import _pending_reply_customer_count
from app.core.config import settings
from app.models import FollowUp, MatchRecord
from app.services.wecom_sync_store import load_latest_kf_sync


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _settings():
    return _admin_attr("settings", settings)


def _pending_reply_customer_count_facade(db: Session) -> int:
    return _admin_attr("_pending_reply_customer_count", _pending_reply_customer_count)(db)


def _sync_notice_block_follow_ups_facade(db: Session) -> None:
    return _admin_attr("_sync_notice_block_follow_ups", lambda session: None)(db)


def _notice_queue_summary_facade(
    db: Session,
    matches: list[MatchRecord] | None,
) -> dict[str, dict[str, int]]:
    default = lambda session, items=None: {
        "total": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
        "cargo": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
        "driver": {"drafted": 0, "blocked": 0, "unnotified": 0, "sent": 0, "failed": 0},
    }
    return _admin_attr("_notice_queue_summary", default)(db, matches)


def _load_latest_kf_sync() -> dict[str, Any]:
    return _admin_attr("load_latest_kf_sync", load_latest_kf_sync)()


def _map_provider_plan_facade() -> dict[str, object]:
    return _admin_attr("_map_provider_plan", _map_provider_plan)()


def _follow_up_read_facade(db: Session, follow_up: FollowUp):
    return _admin_attr("_follow_up_read", _follow_up_read)(db, follow_up)
