from app.api.routes.admin_models import DispatchDedupeRead


def _dispatch_dedupe_summary(result: dict[str, int]) -> str:
    return (
        f"调度去重：关闭重复货源 {result['cargo_closed']} 条，"
        f"关闭重复车源 {result['drivers_closed']} 条，"
        f"关闭重复/失效匹配 {result['matches_closed']} 条"
    )


def _dispatch_dedupe_log_changes(result: dict[str, int]) -> dict[str, int]:
    return dict(result)


def _dispatch_dedupe_read(result: dict[str, int]) -> DispatchDedupeRead:
    return DispatchDedupeRead(**result)
