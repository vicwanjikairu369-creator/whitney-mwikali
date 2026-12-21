
"""
Temporary compatibility bridge for ZAPTRUV.

New modules should import database components from app.db.
Legacy modules can continue importing from app.database during migration.
"""

from app.db.base import Base
from app.db.session import (
    DATABASE_URL,
    SessionLocal,
    engine,
    get_db,
)

__all__ = [
    "Base",
    "DATABASE_URL",
    "SessionLocal",
    "engine",
    "get_db",
]
