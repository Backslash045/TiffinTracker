from typing import Generator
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


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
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
