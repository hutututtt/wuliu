def _match_update_summary(*, match_id: int, status: str) -> str:
    return f"更新匹配：#{match_id} {status}"


def _match_reassign_summary(match_id: int) -> str:
    return f"人工改派匹配：#{match_id}"
