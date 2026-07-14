from dataclasses import dataclass

from app.models import BusinessSession


def _missing_reply_fragment(content: str) -> str:
    text = (content or "").strip()
    prompt_marker = "，麻烦补充一下："
    if prompt_marker in text:
        summary, _, questions = text.partition(prompt_marker)
        questions = questions.strip()
        return f"{summary}：{questions}" if questions else summary
    for suffix in ("，麻烦补充一下。", "麻烦补充一下。"):
        if text.endswith(suffix):
            return text[: -len(suffix)].rstrip("，,。 ")
    return text.rstrip("。")


@dataclass(frozen=True)
class _SessionMissingReplyDraftCandidate:
    session: BusinessSession
    content: str
    missing_fields: list[str]
    marker: str


def _grouped_missing_reply_content(
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> str:
    if len(candidates) == 1:
        return candidates[0].content
    lines = [
        f"{index}. {_missing_reply_fragment(candidate.content)}"
        for index, candidate in enumerate(candidates, 1)
    ]
    return "这几条信息还差点资料，麻烦补充一下：\n" + "\n".join(lines)


def _grouped_missing_fields_text(
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> str:
    if len(candidates) == 1:
        return "、".join(candidates[0].missing_fields)
    return "；".join(
        f"线路{index}: {'、'.join(candidate.missing_fields)}"
        for index, candidate in enumerate(candidates, 1)
    )
