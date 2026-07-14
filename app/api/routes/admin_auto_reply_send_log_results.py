from typing import Any


def _auto_reply_skip_stale_log_changes(
    *,
    customer_id: int,
    match_id: int | None,
    notice_target: str | None,
    session_ids: list[int],
    reason: Any,
) -> dict[str, object]:
    return {
        "customer_id": customer_id,
        "match_id": match_id,
        "notice_target": notice_target,
        "session_ids": session_ids,
        "reason": reason,
    }


def _auto_reply_skip_stale_summary(follow_up_title: str | None) -> str:
    return f"跳过过期自动追问草稿：{follow_up_title}"


def _auto_reply_failure_status_code(error_detail: dict[str, Any]) -> int:
    code = error_detail.get("code")
    if code == "95001":
        return 429
    if code == "wecom_request_failed":
        return 502
    return 409


def _auto_reply_failure_summary(follow_up_title: str | None) -> str:
    return f"发送自动追问失败：{follow_up_title}"


def _auto_reply_failure_log_changes(
    error_detail: dict[str, Any],
    *,
    customer_id: int,
    failed_follow_up_id: int | None,
    match_id: int | None,
    notice_target: str | None,
) -> dict[str, object]:
    return {
        "code": error_detail.get("code"),
        "customer_id": customer_id,
        "failed_follow_up_id": failed_follow_up_id,
        "match_id": match_id,
        "notice_target": notice_target,
    }


def _auto_reply_success_log_changes(
    *,
    customer_id: int,
    message_id: int | None,
    content: str,
    match_id: int | None,
    notice_target: str | None,
    seeded_session_id: int | None,
    closed_duplicate_follow_ups: int,
    refreshed_partial_follow_ups: int,
    recorded_sent_history: bool,
) -> dict[str, object]:
    return {
        "customer_id": customer_id,
        "message_id": message_id,
        "content": content,
        "match_id": match_id,
        "notice_target": notice_target,
        "seeded_session_id": seeded_session_id,
        "closed_duplicate_follow_ups": closed_duplicate_follow_ups,
        "refreshed_partial_follow_ups": refreshed_partial_follow_ups,
        "recorded_sent_history": recorded_sent_history,
    }


def _auto_reply_success_summary(follow_up_title: str | None) -> str:
    return f"发送自动追问：{follow_up_title}"
