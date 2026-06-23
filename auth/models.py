"""
auth/models.py — SQLAlchemy User Model

Defines the User table and provides engine/session management for
the auth subsystem. Uses the same reports.db file as the main app.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()
if settings.DATABASE_URL:
    engine = create_engine(settings.DATABASE_URL)
else:
    DB_PATH = "reports.db"
    engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    """SQLAlchemy model for the users table."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    watchlist_tickers = Column(Text, default="[]")  # JSON-encoded list of ticker strings
    is_admin = Column(Boolean, default=False)

    def get_watchlist(self) -> list[str]:
        """Deserialize the JSON watchlist."""
        try:
            return json.loads(self.watchlist_tickers or "[]")
        except json.JSONDecodeError:
            return []

    def set_watchlist(self, tickers: list[str]):
        """Serialize and set the watchlist."""
        self.watchlist_tickers = json.dumps(tickers)


def create_users_table():
    """Create the users table if it doesn't exist."""
    Base.metadata.create_all(bind=engine)
    logger.info("Users table initialized.")


def get_db():
    """Dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
