from typing import Any


def _dashboard_sync_error(latest_sync: dict[str, Any]) -> Any:
    sync_error = latest_sync.get("error")
    if sync_error and "95007" in sync_error:
        return "消息 token 已失效，等客户再发一条消息会自动同步。"
    return sync_error
