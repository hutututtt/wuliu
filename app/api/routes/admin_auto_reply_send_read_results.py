from app.api.routes.admin_models import FollowUpReplySendRead


def _auto_reply_send_read(
    *,
    follow_up_id: int,
    customer_id: int,
    message_id: int | None,
) -> FollowUpReplySendRead:
    return FollowUpReplySendRead(
        follow_up_id=follow_up_id,
        customer_id=customer_id,
        sent=True,
        message_id=message_id,
    )
