from sqlalchemy import select

from app.core.redis import redis_client
from app.db.session import SessionLocal
from app.jobs.celery_app import celery_app
from app.models import Customer, Message
from app.services.auto_reply_service import AutoReplyService
from app.services.business_session_service import BusinessSessionService
from app.services.contextual_understanding import ContextualUnderstandingService
from app.services.wecom_audit_sync import WeComAuditSyncService
from app.services.wecom_kf_sync import WeComKfSyncService
from app.services.wecom_group_sync import WeComGroupSyncService


@celery_app.task(name="wecom.sync_kf_messages")
def sync_kf_messages(
    token: str | None = None,
    cursor: str | None = None,
    open_kfid: str | None = None,
    limit: int = 1000,
    max_pages: int = 3,
) -> dict:
    with SessionLocal() as db:
        return WeComKfSyncService(db).sync(
            token=token,
            cursor=cursor,
            open_kfid=open_kfid,
            limit=limit,
            max_pages=max_pages,
        )


@celery_app.task(name="wecom.sync_audit_messages")
def sync_audit_messages(limit: int = 100, max_pages: int = 3) -> dict:
    with SessionLocal() as db:
        return WeComAuditSyncService(db).sync(limit=limit, max_pages=max_pages)


@celery_app.task(name="wecom.sync_group_chats")
def sync_group_chats(limit: int = 100, max_pages: int = 5) -> dict:
    with SessionLocal() as db:
        return WeComGroupSyncService(db).sync(limit=limit, max_pages=max_pages)


@celery_app.task(name="sessions.scan_missing_auto_replies")
def scan_missing_auto_replies(limit: int = 100) -> dict:
    with SessionLocal() as db:
        return AutoReplyService(db).scan_missing_session_replies(limit=limit)


@celery_app.task(name="messages.aggregate_customer")
def aggregate_customer_messages(customer_id: int, expected_marker: str | None = None) -> dict:
    key = f"aggregation:customer:{customer_id}"
    marker_key = f"{key}:marker"
    if expected_marker is not None:
        current_marker = redis_client.get(marker_key)
        if current_marker != expected_marker:
            return {
                "status": "postponed",
                "customer_id": customer_id,
                "reason": "newer_messages_pending",
            }
    messages = redis_client.lrange(key, 0, -1)
    if not messages:
        return {"status": "empty", "customer_id": customer_id}
    redis_client.delete(key)
    redis_client.delete(marker_key)

    combined = "\n".join(messages)
    with SessionLocal() as db:
        customer = db.scalar(select(Customer).where(Customer.id == customer_id))
        if not customer:
            return {"status": "missing_customer", "customer_id": customer_id}
        classification = ContextualUnderstandingService(db).understand(customer_id, combined)
        last_message_id = db.scalar(
            select(Message.id)
            .where(
                Message.customer_id == customer_id,
                Message.sender_type == "customer",
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        BusinessSessionService(db).apply_classification(
            customer_id=customer_id,
            classification=classification.classification,
            parsed_result=classification.parsed_result,
            last_message_id=last_message_id,
        )
        auto_reply = {"status": "skipped", "customer_id": customer_id}
        if classification.classification in {"cargo", "driver", "mixed"}:
            session_type = (
                classification.classification
                if classification.classification in {"cargo", "driver"}
                else None
            )
            auto_reply = AutoReplyService(db).send_missing_session_replies_for_message(
                customer_id,
                session_type=session_type,
                last_message_id=last_message_id,
            )
        elif classification.classification == "update" and last_message_id is not None:
            auto_reply = AutoReplyService(db).send_missing_session_replies_for_message(
                customer_id,
                last_message_id=last_message_id,
            )
        return {
            "status": "applied"
            if classification.classification in {"cargo", "driver", "update", "mixed"}
            else "ignored",
            "customer_id": customer_id,
            "message_count": len(messages),
            "classification": classification.classification,
            "parsed_result": classification.parsed_result,
            "last_message_id": last_message_id,
            "auto_reply": auto_reply,
        }
