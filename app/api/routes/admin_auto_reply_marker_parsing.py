import re


def _match_missing_reply_marker(match_id: int, target: str) -> str:
    return f"match:{match_id}:{target}:missing_reply_draft"


def _match_missing_reply_context(content: str | None) -> tuple[int | None, str | None]:
    for raw_line in str(content or "").splitlines():
        text = raw_line.strip()
        if not (text.startswith("match:") and text.endswith(":missing_reply_draft")):
            continue
        parts = text.split(":")
        if len(parts) != 4 or parts[2] not in {"cargo", "driver"}:
            continue
        try:
            return int(parts[1]), parts[2]
        except ValueError:
            continue
    return None, None


def _auto_reply_draft_markers(content: str | None) -> set[str]:
    markers: set[str] = set()
    for raw_line in str(content or "").splitlines():
        text = raw_line.strip()
        if not text:
            continue
        if re.fullmatch(r"business_session:\d+:auto_reply_draft(?::[0-9a-f]{8,64})?", text):
            markers.add(text)
            legacy = re.match(r"(business_session:\d+:auto_reply_draft)", text)
            if legacy:
                markers.add(legacy.group(1))
            continue
        if re.fullmatch(r"match:\d+:(cargo|driver):missing_reply_draft", text):
            markers.add(text)
    return markers


def _auto_reply_draft_marker_groups(content: str | None) -> set[str]:
    groups: set[str] = set()
    for marker in _auto_reply_draft_markers(content):
        if marker.startswith("business_session:"):
            parts = marker.split(":")
            if len(parts) >= 3:
                groups.add(":".join(parts[:3]))
        elif marker.startswith("match:"):
            groups.add(marker)
    return groups


def _session_missing_reply_marker_session_id(marker_group: str) -> int | None:
    match = re.fullmatch(r"business_session:(\d+):auto_reply_draft", marker_group)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _session_missing_reply_marker(session_id: int) -> str:
    return f"business_session:{session_id}:auto_reply_draft"


def _session_missing_reply_marker_session_ids(content: str | None) -> list[int]:
    session_ids: list[int] = []
    seen: set[int] = set()
    for marker in _auto_reply_draft_markers(content):
        match = re.fullmatch(
            r"business_session:(\d+):auto_reply_draft(?::[0-9a-f]{8,64})?",
            marker,
        )
        if not match:
            continue
        session_id = int(match.group(1))
        if session_id in seen:
            continue
        seen.add(session_id)
        session_ids.append(session_id)
    return session_ids
