import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AutoReplyLock

AUTO_REPLY_LOCK_TTL_SECONDS = 300


def auto_reply_missing_session_enabled() -> bool:
    env_value = auto_reply_env_value("AUTO_REPLY_MISSING_SESSION")
    if env_value is not None:
        return env_value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(settings.auto_reply_missing_session)


def parse_env_assignment_value(value: str) -> str:
    text = value.strip()
    if " #" in text:
        text = text.split(" #", 1)[0].rstrip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1]
    return text


def parse_env_assignment(line: str) -> tuple[str, str] | None:
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    if text.startswith("export "):
        text = text.removeprefix("export ").strip()
    key, separator, value = text.partition("=")
    if not separator:
        return None
    key = key.strip()
    if not key:
        return None
    return key, parse_env_assignment_value(value)


def auto_reply_env_value(name: str) -> str | None:
    env_path = settings.model_config.get("env_file") or ".env"
    try:
        with open(str(env_path), encoding="utf-8") as env_file:
            for line in env_file:
                assignment = parse_env_assignment(line)
                if assignment and assignment[0] == name:
                    return assignment[1]
    except OSError:
        pass
    return None


def auto_reply_service_window_setting() -> str:
    env_value = auto_reply_env_value("AUTO_REPLY_SERVICE_WINDOW")
    if env_value is not None:
        return env_value
    return settings.auto_reply_service_window


def auto_reply_service_timezone_setting() -> str:
    env_value = auto_reply_env_value("AUTO_REPLY_SERVICE_TIMEZONE")
    if env_value is not None:
        return env_value or "Asia/Shanghai"
    return settings.auto_reply_service_timezone or "Asia/Shanghai"


def auto_reply_lock_key(marker: str) -> str:
    digest = hashlib.sha256(marker.encode("utf-8")).hexdigest()[:32]
    return f"auto_reply_lock:{digest}"


def acquire_auto_reply_send_locks(
    db: Session,
    *,
    customer_id: int,
    markers: list[str] | set[str],
    ttl_seconds: int = AUTO_REPLY_LOCK_TTL_SECONDS,
) -> tuple[bool, list[str]]:
    lock_keys = [
        auto_reply_lock_key(marker)
        for marker in sorted({marker.strip() for marker in markers if marker.strip()})
    ]
    if not lock_keys:
        return True, []

    now = datetime.now(UTC).replace(tzinfo=None)
    expires_at = now + timedelta(seconds=ttl_seconds)
    try:
        for lock_key in lock_keys:
            existing = db.scalar(
                select(AutoReplyLock).where(AutoReplyLock.lock_key == lock_key).limit(1)
            )
            if existing and existing.expires_at > now:
                db.rollback()
                return False, lock_keys
            if existing:
                db.delete(existing)
                db.flush()
            db.add(
                AutoReplyLock(
                    lock_key=lock_key,
                    customer_id=customer_id,
                    expires_at=expires_at,
                )
            )
            db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        return False, lock_keys
    return True, lock_keys


def release_auto_reply_send_locks(db: Session, lock_keys: list[str]) -> None:
    lock_keys = [lock_key for lock_key in lock_keys if lock_key]
    if not lock_keys:
        return
    locks = db.scalars(select(AutoReplyLock).where(AutoReplyLock.lock_key.in_(lock_keys))).all()
    for lock in locks:
        db.delete(lock)


def parse_service_window(value: str | None) -> tuple[int, int] | None:
    text = (value or "").strip()
    if not text:
        return None
    separator = "-" if "-" in text else "–" if "–" in text else None
    if separator is None:
        return None
    start_text, end_text = [part.strip() for part in text.split(separator, 1)]
    start = parse_hhmm(start_text)
    end = parse_hhmm(end_text)
    if start is None or end is None or start == end:
        return None
    return start, end


def parse_hhmm(value: str) -> int | None:
    try:
        hour_text, minute_text = value.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
    except (TypeError, ValueError):
        return None
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return hour * 60 + minute


def minute_in_service_window(current: int, start: int, end: int) -> bool:
    if start <= end:
        return start <= current < end
    return current >= start or current < end
