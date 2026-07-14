from app.api.routes.admin_match_action_statuses import _match_action_payload


def _match_notice_failed_action_payload() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "notice_failed",
        "label": "处理通知失败",
        "tone": "danger",
        "detail": "企微通知发送失败，先重发或人工标记已通知，避免误以为已触达客户。",
    })


def _match_notice_blocked_after_reach_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "notice_blocked",
        "label": "补通知条件",
        "tone": "warning",
        "detail": "一侧已触达，另一侧通知仍被阻塞，先补齐企微身份或业务资料后再补发。",
    })


def _match_notice_follow_up_action(
    notice_statuses: set[str],
) -> dict[str, str | int]:
    unnotified = "unnotified" in notice_statuses
    return _match_action_payload({
        "key": "notify_now",
        "label": "补发通知" if unnotified else "刷新通知",
        "tone": "success",
        "detail": (
            "一侧已触达，另一侧还未生成通知，先补发另一侧通知。"
            if unnotified
            else "一侧通知内容已随业务资料变化过期，先刷新并补发当前通知。"
        ),
    })


def _match_notice_remaining_draft_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "send_notice",
        "label": "发通知",
        "tone": "success",
        "detail": "一侧已触达，另一侧通知草稿待发，先把剩余通知发出去。",
    })


def _match_notice_wait_reply_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "wait_reply",
        "label": "等回复",
        "tone": "info",
        "detail": "通知已发送，等待客户反馈后确认。",
    })


def _match_notice_stale_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "notify_now",
        "label": "刷新通知",
        "tone": "success",
        "detail": "已有历史通知内容与当前资料不一致，先重新生成并发送当前通知。",
    })


def _match_pending_draft_notice_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "send_notice",
        "label": "发通知",
        "tone": "success",
        "detail": "通知草稿已生成，先发送企微通知或电话/私微触达后人工标记已通知。",
    })


def _match_pending_blocked_notice_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "notice_blocked",
        "label": "补通知条件",
        "tone": "warning",
        "detail": "通知条件仍被阻塞，先补齐企微身份或发送条件后再生成通知。",
    })
