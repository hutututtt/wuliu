from typing import Any


def _customer_reply_failed_log_changes(
    error_detail: dict[str, Any],
    *,
    follow_up_id: int | None,
    match_id: int | None,
) -> dict[str, object]:
    return {
        "code": error_detail.get("code"),
        "follow_up_id": follow_up_id,
        "match_id": match_id,
    }


def _customer_reply_failed_summary(customer_name: str | int | None) -> str:
    return f"回复失败：{customer_name}"


def _customer_reply_log_changes(
    *,
    message_id: int | None,
    match_id: int | None,
    closed_reply_failed_follow_ups: int,
) -> dict[str, object]:
    return {
        "message_id": message_id,
        "match_id": match_id,
        "closed_reply_failed_follow_ups": closed_reply_failed_follow_ups,
    }


def _customer_reply_summary(customer_name: str | int | None) -> str:
    return f"回复客户：{customer_name}"
