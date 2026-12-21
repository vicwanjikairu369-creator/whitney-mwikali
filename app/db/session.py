from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import BASE_DIR, settings


def resolve_database_url(url: str) -> str:
    """Resolve relative SQLite database paths against the project root."""
    if url.startswith("sqlite:///") and not url.endswith(":memory:"):
        database_file = Path(
            url.removeprefix("sqlite:///")
        ).expanduser()

        if not database_file.is_absolute():
            database_file = BASE_DIR / database_file

        database_file.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{database_file}"

    return url


DATABASE_URL = resolve_database_url(settings.database_url)

connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=False,
)


if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    autocommit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
