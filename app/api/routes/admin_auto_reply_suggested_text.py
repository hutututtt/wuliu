def _auto_reply_advice_prefix(text: str) -> str | None:
    for prefix in ("建议人工发送：", "建议发送：", "建议人工发送:", "建议发送:"):
        if text.startswith(prefix):
            return prefix
    return None


def _auto_reply_metadata_line(text: str) -> bool:
    return (
        text.startswith("缺失字段：")
        or text.startswith("缺失字段:")
        or text.startswith("来源：")
        or text.startswith("来源:")
        or text.startswith("business_session:")
        or text.startswith("auto_reply:")
        or text.startswith("match:")
        or text.startswith("customer:")
    )


def _auto_reply_follow_up_suggested_text(content: str | None) -> str | None:
    lines = str(content or "").splitlines()
    collected: list[str] = []
    collecting = False
    for raw_line in lines:
        text = raw_line.strip()
        prefix = _auto_reply_advice_prefix(text)
        if prefix:
            collecting = True
            collected.append(text[len(prefix):].strip())
            continue
        if not collecting:
            continue
        if _auto_reply_metadata_line(text):
            break
        collected.append(raw_line.rstrip())
    suggested = "\n".join(collected).strip()
    return suggested or None
