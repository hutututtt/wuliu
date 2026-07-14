from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "logistics_wecom",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    imports=("app.jobs.tasks",),
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=False,
    beat_schedule={
        "wecom-sync-kf-messages": {
            "task": "wecom.sync_kf_messages",
            "schedule": settings.wecom_sync_interval_seconds,
            "kwargs": {"max_pages": 2},
        },
        "wecom-sync-audit-messages": {
            "task": "wecom.sync_audit_messages",
            "schedule": settings.wecom_audit_sync_interval_seconds,
            "kwargs": {"max_pages": 2},
        },
        "wecom-sync-group-chats": {
            "task": "wecom.sync_group_chats",
            "schedule": settings.wecom_group_sync_interval_seconds,
            "kwargs": {"max_pages": 2},
        },
        "scan-missing-auto-replies": {
            "task": "sessions.scan_missing_auto_replies",
            "schedule": settings.auto_reply_scan_interval_seconds,
            "kwargs": {"limit": 100},
        },
    },
)
