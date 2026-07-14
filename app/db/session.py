from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


if settings.database_url.startswith("sqlite:///"):
    sqlite_path = settings.database_url.removeprefix("sqlite:///")
    if sqlite_path and sqlite_path != ":memory:":
        Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)

connect_args = (
    {"check_same_thread": False, "timeout": 60.0}
    if settings.database_url.startswith("sqlite")
    else {}
)
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=120000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_lightweight_schema_updates()


def _ensure_lightweight_schema_updates() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("geo_routes"):
        from app.models.geo_route import GeoRoute

        GeoRoute.__table__.create(bind=engine, checkfirst=True)
    if not inspector.has_table("ai_learning_candidates"):
        from app.models.ai_learning_candidate import AILearningCandidate

        AILearningCandidate.__table__.create(bind=engine, checkfirst=True)
    if not inspector.has_table("match_records"):
        match_columns = set()
    else:
        match_columns = {column["name"] for column in inspector.get_columns("match_records")}
    for table_name, model_path, model_name in (
        ("auto_reply_locks", "app.models.auto_reply_lock", "AutoReplyLock"),
        ("wecom_audit_states", "app.models.wecom_audit_state", "WeComAuditState"),
        ("wecom_group_chats", "app.models.wecom_group_chat", "WeComGroupChat"),
        ("wecom_group_members", "app.models.wecom_group_member", "WeComGroupMember"),
    ):
        if not inspector.has_table(table_name):
            module = __import__(model_path, fromlist=[model_name])
            getattr(module, model_name).__table__.create(bind=engine, checkfirst=True)
    driver_columns = (
        {column["name"] for column in inspector.get_columns("drivers")}
        if inspector.has_table("drivers")
        else set()
    )
    message_columns = (
        {column["name"] for column in inspector.get_columns("messages")}
        if inspector.has_table("messages")
        else set()
    )
    with engine.begin() as connection:
        if "details" not in match_columns and match_columns:
            column_type = "JSON" if not settings.database_url.startswith("sqlite") else "JSON"
            connection.execute(text(f"ALTER TABLE match_records ADD COLUMN details {column_type}"))
        if "current_address" not in driver_columns and driver_columns:
            connection.execute(text("ALTER TABLE drivers ADD COLUMN current_address VARCHAR(255)"))
        if "target_address" not in driver_columns and driver_columns:
            connection.execute(text("ALTER TABLE drivers ADD COLUMN target_address VARCHAR(255)"))
        if "processed_content" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN processed_content TEXT"))
        if "training_label" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN training_label VARCHAR(32)"))
        if "training_note" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN training_note TEXT"))
        if "training_labeled_at" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN training_labeled_at DATETIME"))
        if "parsing_meta" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN parsing_meta JSON"))
        if "audit_seq" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN audit_seq BIGINT"))
        if "roomid" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN roomid VARCHAR(128)"))
        if "from_userid" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN from_userid VARCHAR(128)"))
        if "tolist" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN tolist JSON"))
        if "action" not in message_columns and message_columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN action VARCHAR(32)"))
        if match_columns and settings.database_url.startswith("sqlite"):
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_match_records_notice_cargo_status "
                    "ON match_records (json_extract(details, '$.notices.cargo.status'))"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_match_records_notice_driver_status "
                    "ON match_records (json_extract(details, '$.notices.driver.status'))"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_match_records_notice_cargo_failed_at "
                    "ON match_records (json_extract(details, '$.notices.cargo.last_failed_at'))"
                )
            )
            connection.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_match_records_notice_driver_failed_at "
                    "ON match_records (json_extract(details, '$.notices.driver.last_failed_at'))"
                )
            )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
