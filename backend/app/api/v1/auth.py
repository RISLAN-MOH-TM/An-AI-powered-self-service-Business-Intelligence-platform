from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.auth import TokenResponse, UserLogin, UserOut, UserRegister
from app.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["auth"])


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
    normalised_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalised_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            event_type="auth.login_failed",
            details={"email": normalised_email},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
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
