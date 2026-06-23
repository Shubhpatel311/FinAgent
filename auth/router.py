"""
auth/router.py — Auth API Endpoints (Tier 4)

Sub-router for:
  POST  /auth/register
  POST  /auth/login
  GET   /auth/me
  PATCH /auth/watchlist
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy.orm import Session

from auth.models import get_db, User
from auth.crud import create_user, get_user_by_email, verify_password, update_watchlist
from auth.jwt import create_access_token, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Request / Response Models ────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: str = Field(..., description="User email address", examples=["user@example.com"])
    password: str = Field(..., description="Password (min 6 chars)", min_length=6)


class LoginRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="Password")


class WatchlistRequest(BaseModel):
    tickers: list[str] = Field(..., description="List of ticker symbols", examples=[["NVDA", "AAPL"]])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    watchlist_tickers: list[str]
    is_admin: bool
    created_at: str


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user account."""
    existing = get_user_by_email(db, request.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = create_user(db, request.email, request.password)
    return UserResponse(
        id=user.id,
        email=user.email,
        watchlist_tickers=user.get_watchlist(),
        is_admin=user.is_admin,
        created_at=user.created_at.isoformat() if user.created_at else "",
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate and receive a JWT access token."""
    user = get_user_by_email(db, request.email)
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token({"sub": user.email, "user_id": user.id})
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)):
    """Get the currently authenticated user's profile."""
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        watchlist_tickers=current_user.get_watchlist(),
        is_admin=current_user.is_admin,
        created_at=current_user.created_at.isoformat() if current_user.created_at else "",
    )


@router.patch("/watchlist")
async def watchlist(
    request: WatchlistRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the authenticated user's watchlist tickers."""
    updated = update_watchlist(db, current_user, request.tickers)
    return {"watchlist_tickers": updated}
