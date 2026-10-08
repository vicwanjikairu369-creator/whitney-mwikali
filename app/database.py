from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import BASE_DIR, settings

class Base(DeclarativeBase):
    pass

database_url = settings.database_url
if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
    database_file = Path(database_url.removeprefix("sqlite:///")).expanduser()
    if not database_file.is_absolute():
        database_file = BASE_DIR / database_file
    database_file.parent.mkdir(parents=True, exist_ok=True)
    database_url = f"sqlite:///{database_file}"

_connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=_connect_args, echo=False)
if database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()