from app.api.routes.admin_models import RuntimeHealthItem
from app.api.routes.admin_runtime_check_base import _runtime_health_item, _timed_check
from app.jobs.celery_app import celery_app


def _celery_worker_online_summary(worker_count: int) -> str:
    return f"检测到 {worker_count} 个 Celery Worker 在线。"


def _celery_worker_health_item() -> RuntimeHealthItem:
    ping_result = None

    def check_celery_workers() -> None:
        nonlocal ping_result
        ping_result = celery_app.control.inspect(timeout=1).ping()

    inspect_ok, latency_ms, error = _timed_check(check_celery_workers)
    worker_status = "warning"
    worker_tone = "warning"
    worker_summary = "未检测到 Celery Worker 在线，回调触发的同步任务可能不会自动执行。"
    worker_detail = error
    if inspect_ok:
        if ping_result:
            worker_status = "ready"
            worker_tone = "ok"
            worker_summary = _celery_worker_online_summary(len(ping_result))
            worker_detail = ", ".join(sorted(ping_result.keys()))
        else:
            worker_detail = "inspect ping 返回空，可能未启动 worker。"
    return _runtime_health_item(
        "celery_worker",
        "Celery Worker",
        worker_status,
        worker_tone,
        worker_summary,
        detail=worker_detail,
        next_step=None
        if worker_status == "ready"
        else "启动 Celery Worker，确保企业微信回调后的同步任务和消息聚合任务能自动执行。",
        command=None
        if worker_status == "ready"
        else ".venv/bin/celery -A app.jobs.celery_app.celery_app worker --loglevel=info",
        latency_ms=latency_ms,
    )
