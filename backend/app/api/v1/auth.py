import hashlib
import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import PasswordResetRequest, User
from app.models.workspace import Workspace
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["auth"])


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    normalised_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalised_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalised_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="user",
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    db.flush()

    default_ws = Workspace(
        user_id=user.id,
        name="My Workspace",
        description="Default workspace for uploaded datasets and analyses.",
    )
    db.add(default_ws)
    record_audit_event(
        db,
        event_type="auth.register",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    settings = get_settings()
    normalised_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalised_email))
    now = datetime.now(timezone.utc)

    # Brute-force protection: reject while the account is temporarily locked
    if user is not None:
        locked_until = _as_utc(user.locked_until)
        if locked_until is not None and now < locked_until:
            minutes_left = max(1, math.ceil((locked_until - now).total_seconds() / 60))
            record_audit_event(
                db,
                event_type="auth.login_blocked_locked",
                user_id=user.id,
                resource_type="user",
                resource_id=user.id,
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Too many failed sign-in attempts. Try again in {minutes_left} minute(s) "
                    "or ask an administrator to reset your password."
                ),
            )

    if user is None or not verify_password(payload.password, user.password_hash):
        details = {"email": normalised_email}
        if user is not None:
            user.failed_login_count = (user.failed_login_count or 0) + 1
            if user.failed_login_count >= max(1, settings.MAX_FAILED_LOGINS):
                user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                user.failed_login_count = 0
                details["locked"] = True
        record_audit_event(
            db,
            event_type="auth.login_failed",
            user_id=user.id if user is not None else None,
            details=details,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Successful password check resets the lockout counters
    user.failed_login_count = 0
    user.locked_until = None

    if not user.is_active:
        record_audit_event(
            db,
            event_type="auth.login_blocked_suspended",
            user_id=user.id,
            resource_type="user",
            resource_id=user.id,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended. Contact an administrator.",
        )

    record_audit_event(
        db,
        event_type="auth.login",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Submit an admin-assisted password reset request.

    Always returns a neutral message so account existence cannot be enumerated.
    """
    normalised_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalised_email))
    if user is not None:
        existing_pending = db.scalar(
            select(PasswordResetRequest).where(
                PasswordResetRequest.user_id == user.id,
                PasswordResetRequest.status == "pending",
            )
        )
        if existing_pending is None:
            req = PasswordResetRequest(
                user_id=user.id,
                email=user.email,
                note=payload.note.strip(),
                status="pending",
            )
            db.add(req)
            db.flush()
            record_audit_event(
                db,
                event_type="auth.password_reset_requested",
                user_id=user.id,
                resource_type="password_reset_request",
                resource_id=req.id,
            )
            db.commit()

    return {
        "message": (
            "If an account with that email exists, a reset request has been sent to the "
            "administrator. They will share a one-time reset link or temporary password with you."
        )
    }


@router.post("/reset-password")
def reset_password_with_token(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = _hash_reset_token(payload.token)
    req = db.scalar(
        select(PasswordResetRequest).where(PasswordResetRequest.token_hash == token_hash)
    )
    if req is None or req.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used password reset token.",
        )

    expires = _as_utc(req.expires_at)
    if expires is None or datetime.now(timezone.utc) > expires:
        req.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset token has expired. Ask an administrator for a new one.",
        )

    user = db.get(User, req.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated user account not found.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.failed_login_count = 0
    user.locked_until = None
    req.status = "used"
    req.used_at = datetime.now(timezone.utc)

    record_audit_event(
        db,
        event_type="auth.password_reset_completed",
        user_id=user.id,
        resource_type="password_reset_request",
        resource_id=req.id,
    )
    db.commit()
    return {"message": "Password updated successfully. You can now sign in with your new password."}


@router.post("/change-password", response_model=UserOut)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False
    record_audit_event(
        db,
        event_type="auth.password_changed",
        user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
