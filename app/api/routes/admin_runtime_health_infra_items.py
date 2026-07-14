from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes.admin_models import RuntimeHealthItem
from app.api.routes.admin_runtime_checks import (
    _redis_url_check,
    _runtime_health_item,
    _timed_check,
)
from app.core.config import settings
from app.core.redis import redis_client


def _database_health_item(db: Session) -> RuntimeHealthItem:
    ok, latency_ms, error = _timed_check(lambda: db.execute(text("SELECT 1")).scalar())
    return _runtime_health_item(
        "database",
        "数据库",
        "ready" if ok else "down",
        "ok" if ok else "danger",
        "数据库连接正常。" if ok else "数据库连接失败。",
        detail=None if ok else error,
        next_step=None if ok else "检查 DATABASE_URL、数据库进程和网络连通性。",
        latency_ms=latency_ms,
    )


def _redis_health_item() -> RuntimeHealthItem:
    ok, latency_ms, error = _timed_check(redis_client.ping)
    return _runtime_health_item(
        "redis",
        "Redis",
        "ready" if ok else "down",
        "ok" if ok else "danger",
        "Redis 可用，消息聚合缓存可以正常工作。"
        if ok
        else "Redis 不可用，消息聚合会降级跳过。",
        detail=settings.redis_url if ok else error,
        next_step=None if ok else "启动 Redis，或修正 REDIS_URL 后重启后端。",
        command=None if ok else "docker compose up -d redis",
        latency_ms=latency_ms,
    )


def _celery_broker_health_item() -> RuntimeHealthItem:
    ok, latency_ms, error = _timed_check(lambda: _redis_url_check(settings.celery_broker_url))
    return _runtime_health_item(
        "celery_broker",
        "Celery Broker",
        "ready" if ok else "down",
        "ok" if ok else "danger",
        "Celery Broker 可连接，后台任务可以投递。"
        if ok
        else "Celery Broker 不可连接，异步任务无法投递。",
        detail=settings.celery_broker_url if ok else error,
        next_step=None if ok else "启动 Redis/Broker，或修正 CELERY_BROKER_URL。",
        command=None if ok else "docker compose up -d redis",
        latency_ms=latency_ms,
    )


def _celery_backend_health_item() -> RuntimeHealthItem:
    ok, latency_ms, error = _timed_check(lambda: _redis_url_check(settings.celery_result_backend))
    return _runtime_health_item(
        "celery_backend",
        "Celery 结果后端",
        "ready" if ok else "warning",
        "ok" if ok else "warning",
        "Celery 结果后端可连接。" if ok else "Celery 结果后端不可连接，任务结果查询会受影响。",
        detail=settings.celery_result_backend if ok else error,
        next_step=None if ok else "启动结果后端，或修正 CELERY_RESULT_BACKEND。",
        command=None if ok else "docker compose up -d redis",
        latency_ms=latency_ms,
    )
