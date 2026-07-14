from typing import Any


def _notice_block_marker(match_id: int, target: str) -> str:
    return f"match:{match_id}:{target}:notice_blocked"


def _notice_block_target_label(target: str) -> str:
    return "货主" if target == "cargo" else "司机"


def _notice_block_title(target: str) -> str:
    return f"补全{_notice_block_target_label(target)}企微通知资料"


def _notice_block_missing_fields(reply_prompt: dict[str, Any]) -> list[str]:
    return [
        str(item).strip()
        for item in reply_prompt.get("missing_fields", [])
        if str(item).strip()
    ]


def _notice_block_content(
    *,
    match_id: int,
    target: str,
    reason: str,
    reply_prompt: dict[str, Any] | None,
) -> str:
    label = _notice_block_target_label(target)
    content_lines = [f"匹配 #{match_id} 暂不能通知{label}：{reason}。"]
    if reply_prompt:
        missing_fields = _notice_block_missing_fields(reply_prompt)
        content_lines.append(f"建议追问：{reply_prompt['content']}")
        if missing_fields:
            content_lines.append(f"缺失字段：{'、'.join(missing_fields)}")
    content_lines.append(_notice_block_marker(match_id, target))
    return "\n".join(content_lines)
