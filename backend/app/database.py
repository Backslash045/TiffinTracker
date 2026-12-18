from typing import Generator
from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine
from app.config import settings
import app.models  # noqa: F401

db_url = settings.database_url_normalized
is_sqlite = db_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(
    db_url,
    echo=False,
    connect_args=connect_args,
    pool_pre_ping=not is_sqlite,
)


def _upgrade_v1_to_v2_if_needed() -> None:
    """If legacy single-user tables exist without user_id, recreate for multi-user schema."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "packageconfig" in tables:
        cols = {col["name"] for col in inspector.get_columns("packageconfig")}
        if "user_id" not in cols:
            with engine.begin() as conn:
                conn.execute(text("DROP TABLE IF EXISTS tiffinlog"))
                conn.execute(text("DROP TABLE IF EXISTS packageconfig"))


def _ensure_package_columns() -> None:
    """Safely add new optional columns on existing databases."""
    inspector = inspect(engine)
    if "packageconfig" not in inspector.get_table_names():
        return
    cols = {col["name"] for col in inspector.get_columns("packageconfig")}
    with engine.begin() as conn:
        if "whatsapp_phone_number_id" not in cols:
            conn.execute(text("ALTER TABLE packageconfig ADD COLUMN whatsapp_phone_number_id VARCHAR"))
        if "is_paused" not in cols:
            conn.execute(text("ALTER TABLE packageconfig ADD COLUMN is_paused BOOLEAN DEFAULT FALSE"))


def init_db() -> None:
    _upgrade_v1_to_v2_if_needed()
    SQLModel.metadata.create_all(engine)
    _ensure_package_columns()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
