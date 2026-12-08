from typing import Generator
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select
from app.config import settings
from app.models import PackageConfig

db_url = settings.database_url_normalized
is_sqlite = db_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(
    db_url,
    echo=False,
    connect_args=connect_args,
    pool_pre_ping=not is_sqlite,
)

NEW_PACKAGE_COLUMNS = [
    ("payment_day_of_month", "INTEGER"),
    ("veg_price", "DOUBLE PRECISION" if not is_sqlite else "REAL"),
    ("nonveg_price", "DOUBLE PRECISION" if not is_sqlite else "REAL"),
    ("whatsapp_phone", "VARCHAR"),
    ("last_reminder_sent_at", "TIMESTAMP WITH TIME ZONE" if not is_sqlite else "TIMESTAMP"),
    ("pending_reminder_for_date", "VARCHAR"),
]


def _migrate_package_columns() -> None:
    """Safely add new columns to an existing packageconfig table without losing data."""
    sqlite_dialect = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if sqlite_dialect:
            existing = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(packageconfig)")).fetchall()
            }
            for col_name, _ in NEW_PACKAGE_COLUMNS:
                if col_name not in existing:
                    col_type = "INTEGER" if col_name == "payment_day_of_month" else (
                        "REAL" if col_name in {"veg_price", "nonveg_price"} else (
                            "TIMESTAMP" if col_name == "last_reminder_sent_at" else "VARCHAR"
                        )
                    )
                    conn.execute(text(f"ALTER TABLE packageconfig ADD COLUMN {col_name} {col_type}"))
        else:
            for col_name, col_type in NEW_PACKAGE_COLUMNS:
                conn.execute(
                    text(
                        f"ALTER TABLE packageconfig ADD COLUMN IF NOT EXISTS {col_name} {col_type}"
                    )
                )


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _migrate_package_columns()
    with Session(engine) as session:
        existing = session.exec(select(PackageConfig).where(PackageConfig.id == 1)).first()
        if not existing:
            default_pkg = PackageConfig(
                id=1,
                package_name="Default Package",
                active_slots_json='["Morning", "Afternoon", "Night"]',
                meals_per_day=3,
                low_balance_threshold=3,
                is_configured=False,
                onboarding_state="none",
            )
            session.add(default_pkg)
            session.commit()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
