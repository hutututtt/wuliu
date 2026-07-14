from app.api.routes.admin_match_action_statuses import _match_action_payload


def _match_terminal_status_action(status: str | None) -> dict[str, str | int] | None:
    if status == "completed":
        return _match_action_payload({
            "key": "done",
            "label": "已完成",
            "tone": "success",
            "detail": "匹配已完成，可用于复盘运输过程和客户记录。",
        })
    if status == "confirmed":
        return _match_action_payload({
            "key": "complete_trip",
            "label": "推进成交",
            "tone": "success",
            "detail": "双方已确认，装卸完成后及时点完成并记录运输结果。",
        })
    if status in {"rejected", "superseded"}:
        return _match_action_payload({
            "key": "closed",
            "label": "已关闭",
            "tone": "muted",
            "detail": "该匹配已结束，不再作为当前调度优先项。",
        })
    return None
