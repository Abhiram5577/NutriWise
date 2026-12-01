"""Authentication router — registration, login, token refresh, and account management."""

import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.models.deficiency_assessment import DeficiencyAssessment
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserResponse,
    UserProfileUpdate,
    ChangePasswordRequest,
    DeleteAccountRequest,
    Token,
    RefreshTokenRequest,
)
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    get_current_user,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Lightweight per-IP sliding-window rate limiter for auth endpoints
_AUTH_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)
_AUTH_LIMIT = 30
_AUTH_WINDOW_S = 60.0


def _enforce_auth_rate_limit(request: Request, action: str) -> None:
    ip = request.client.host if request.client else "unknown"
    key = f"{action}:{ip}"
    now = time.monotonic()
    bucket = _AUTH_BUCKETS[key]
    while bucket and (now - bucket[0]) > _AUTH_WINDOW_S:
        bucket.popleft()
    if len(bucket) >= _AUTH_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please wait a minute and try again.",
        )
    bucket.append(now)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Register a new user in PostgreSQL."""
    _enforce_auth_rate_limit(request, "register")

    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken.",
        )

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        username=user_data.username,
        hashed_password=hash_password(user_data.password),
        notification_prefs={"meal_reminders": True, "insight_alerts": True, "weekly_digest": True},
        read_notification_ids=[],
    )
    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(exc)}")


@router.post("/login", response_model=Token)
def login(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate a user and return JWT access + refresh tokens."""
    _enforce_auth_rate_limit(request, "login")

    user = db.query(User).filter(User.email == credentials.email).first()

    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    tv = int(user.token_version or 1)
    access_token = create_access_token(data={"sub": str(user.id), "tv": tv})
    refresh_token = create_refresh_token(data={"sub": str(user.id), "tv": tv})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "refresh_token": refresh_token,
    }


@router.post("/refresh", response_model=Token)
def refresh_token(body: RefreshTokenRequest, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a new access token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(body.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id_str: str = payload.get("sub")
        token_type: str = payload.get("type")
        token_version = int(payload.get("tv", 1))
        if user_id_str is None or token_type != "refresh":
            raise credentials_exception
        user_id = int(user_id_str)
    except (JWTError, ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or int(user.token_version or 1) != token_version:
        raise credentials_exception

    tv = int(user.token_version or 1)
    new_access_token = create_access_token(data={"sub": str(user.id), "tv": tv})
    new_refresh_token = create_refresh_token(data={"sub": str(user.id), "tv": tv})

    return {
        "access_token": new_access_token,
        "token_type": "bearer",
        "refresh_token": new_refresh_token,
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user's info."""
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(
    updates: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update authenticated user's personal profile, notification prefs, or read notification IDs."""
    payload = updates.model_dump(exclude_unset=True)
    if "email" in payload and payload["email"] and payload["email"] != current_user.email:
        conflict = db.query(User).filter(User.email == payload["email"], User.id != current_user.id).first()
        if conflict:
            raise HTTPException(status_code=409, detail="Email is already in use by another account.")

    for field, value in payload.items():
        setattr(current_user, field, value)

    try:
        db.commit()
        db.refresh(current_user)
        return current_user
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update profile: {str(exc)}")


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify current password, update hash, invalidate stale sessions, and rotate active tokens."""
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if verify_password(body.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=400,
            detail="New password must be different from your current password.",
        )

    current_user.hashed_password = hash_password(body.new_password)
    current_user.token_version = int(current_user.token_version or 1) + 1
    try:
        db.commit()
        db.refresh(current_user)
        tv = int(current_user.token_version or 1)
        new_access_token = create_access_token(data={"sub": str(current_user.id), "tv": tv})
        new_refresh_token = create_refresh_token(data={"sub": str(current_user.id), "tv": tv})
        return {
            "message": "Password updated successfully. Other sessions have been signed out.",
            "access_token": new_access_token,
            "token_type": "bearer",
            "refresh_token": new_refresh_token,
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update password: {str(exc)}")


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    body: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify password and permanently delete the authenticated user and all associated records."""
    if not verify_password(body.password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect password. Account was not deleted.")
    try:
        db.query(DeficiencyAssessment).filter(DeficiencyAssessment.user_id == current_user.id).delete(synchronize_session=False)
        db.delete(current_user)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete account: {str(exc)}")
