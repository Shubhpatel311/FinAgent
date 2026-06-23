"""
auth/crud.py — User CRUD Operations

Provides create_user (bcrypt hash), get_user_by_email,
verify_password, and update_watchlist functions.
"""

from __future__ import annotations

import logging

from passlib.context import CryptContext
from sqlalchemy.orm import Session

from auth.models import User

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_user(db: Session, email: str, password: str) -> User:
    """Create a new user with bcrypt-hashed password."""
    hashed = pwd_context.hash(password)
    user = User(email=email.lower().strip(), hashed_password=hashed)
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created user: %s", email)
    return user


def get_user_by_email(db: Session, email: str) -> User | None:
    """Look up a user by email address."""
    return db.query(User).filter(User.email == email.lower().strip()).first()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def update_watchlist(db: Session, user: User, tickers: list[str]) -> list[str]:
    """Update a user's watchlist tickers."""
    cleaned = [t.upper().strip() for t in tickers if t.strip()]
    user.set_watchlist(cleaned)
    db.commit()
    db.refresh(user)
    logger.info("Updated watchlist for %s: %s", user.email, cleaned)
    return cleaned
