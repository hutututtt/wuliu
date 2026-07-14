def _unique_session_ids(session_ids: list[int]) -> list[int]:
    unique_ids: list[int] = []
    seen: set[int] = set()
    for session_id in session_ids:
        if session_id in seen:
            continue
        seen.add(session_id)
        unique_ids.append(session_id)
    return unique_ids
