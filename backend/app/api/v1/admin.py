import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import require_admin
from app.core.security import hash_password
from app.models.audit import AuditLog
from app.models.dataset import Dataset
from app.models.query import QueryHistory
from app.models.user import PasswordResetRequest, User
from app.models.workspace import Workspace
from app.schemas.admin import (
    AdminCreateUserRequest,
    AdminOverviewOut,
    AdminResetPasswordRequest,
    AdminUpdateUserRequest,
    AdminUserOut,
    AuditLogOut,
    PasswordResetRequestOut,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/admin", tags=["admin"])


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _user_to_out(user: User, db: Session) -> AdminUserOut:
    ws_ids = list(
        db.scalars(select(Workspace.id).where(Workspace.user_id == user.id)).all()
    )
    ds_count = (
        int(
            db.scalar(
                select(func.count(Dataset.id)).where(Dataset.workspace_id.in_(ws_ids))
            )
            or 0
        )
        if ws_ids
        else 0
    )
    q_count = (
        int(
            db.scalar(
                select(func.count(QueryHistory.id)).where(
                    QueryHistory.workspace_id.in_(ws_ids)
                )
            )
            or 0
        )
        if ws_ids
        else 0
    )
    return AdminUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        workspace_count=len(ws_ids),
        dataset_count=ds_count,
        query_count=q_count,
        created_at=user.created_at,
    )


@router.get("/overview", response_model=AdminOverviewOut)
def admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_users = int(
        db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    )
    admin_users = int(
        db.scalar(select(func.count(User.id)).where(User.role == "admin")) or 0
    )
    pending_resets = int(
        db.scalar(
            select(func.count(PasswordResetRequest.id)).where(
                PasswordResetRequest.status == "pending"
            )
        )
        or 0
    )
    total_datasets = int(db.scalar(select(func.count(Dataset.id))) or 0)
    total_queries = int(db.scalar(select(func.count(QueryHistory.id))) or 0)
    blocked_queries = int(
        db.scalar(
            select(func.count(AuditLog.id)).where(
                AuditLog.event_type.in_(["query.blocked", "duckdb_explorer.blocked"])
            )
        )
        or 0
    )
    return AdminOverviewOut(
        total_users=total_users,
        active_users=active_users,
        suspended_users=total_users - active_users,
        admin_users=admin_users,
        pending_reset_requests=pending_resets,
        total_datasets=total_datasets,
        total_queries=total_queries,
        blocked_queries=blocked_queries,
    )


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    search: str = Query(default="", max_length=120),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(User).order_by(User.created_at.desc())
    if search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.full_name.ilike(like)))
    users = db.scalars(stmt).all()
    return [_user_to_out(u, db) for u in users]


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    normalised_email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == normalised_email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalised_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        must_change_password=payload.must_change_password,
    )
    db.add(user)
    db.flush()
    db.add(
        Workspace(
            user_id=user.id,
            name="My Workspace",
            description="Default workspace created by administrator.",
        )
    )
    record_audit_event(
        db,
        event_type="admin.user_created",
        user_id=admin.id,
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return _user_to_out(user, db)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == admin.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot suspend your own admin account.",
            )
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own admin role.",
            )

    changes: dict = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changes["full_name"] = user.full_name
    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if new_email != user.email:
            dup = db.scalar(select(User).where(User.email == new_email))
            if dup is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another account already uses this email.",
                )
            user.email = new_email
            changes["email"] = new_email
    if payload.role is not None:
        user.role = payload.role
        changes["role"] = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = payload.is_active
    if payload.must_change_password is not None:
        user.must_change_password = payload.must_change_password
        changes["must_change_password"] = payload.must_change_password

    record_audit_event(
        db,
        event_type="admin.user_updated",
        user_id=admin.id,
        resource_type="user",
        resource_id=user.id,
        details=changes,
    )
    db.commit()
    db.refresh(user)
    return _user_to_out(user, db)


@router.post("/users/{user_id}/reset-password")
def admin_reset_user_password(
    user_id: str,
    payload: AdminResetPasswordRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Issue either a one-time reset link/token OR a temporary password (forces change on login)."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    settings = get_settings()
    if payload.mode == "temp_password":
        temp_pw = payload.temp_password or secrets.token_urlsafe(9)
        user.password_hash = hash_password(temp_pw)
        user.must_change_password = True
        user.failed_login_count = 0
        user.locked_until = None
        # Close any pending reset requests since admin issued a temp password
        pending_reqs = db.scalars(
            select(PasswordResetRequest).where(
                PasswordResetRequest.user_id == user.id,
                PasswordResetRequest.status == "pending",
            )
        ).all()
        for r in pending_reqs:
            r.status = "used"
            r.handled_by = admin.id
            r.used_at = datetime.now(timezone.utc)

        record_audit_event(
            db,
            event_type="admin.temp_password_set",
            user_id=admin.id,
            resource_type="user",
            resource_id=user.id,
            details={"target_email": user.email},
        )
        db.commit()
        return {
            "mode": "temp_password",
            "user_email": user.email,
            "temp_password": temp_pw,
            "message": "Temporary password set. User will be asked to change it after signing in.",
        }

    # Mode: one-time reset token (default, recommended)
    raw_token = secrets.token_urlsafe(24)
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
    )
    req = PasswordResetRequest(
        user_id=user.id,
        email=user.email,
        note="Issued directly by administrator",
        status="approved",
        token_hash=_hash_token(raw_token),
        expires_at=expires_at,
        handled_by=admin.id,
    )
    db.add(req)
    db.flush()
    record_audit_event(
        db,
        event_type="admin.reset_token_issued",
        user_id=admin.id,
        resource_type="password_reset_request",
        resource_id=req.id,
        details={"target_email": user.email, "expires_minutes": settings.RESET_TOKEN_EXPIRE_MINUTES},
    )
    db.commit()
    return {
        "mode": "reset_token",
        "user_email": user.email,
        "token": raw_token,
        "reset_path": f"/reset-password?token={raw_token}",
        "expires_at": expires_at.isoformat(),
        "expires_minutes": settings.RESET_TOKEN_EXPIRE_MINUTES,
        "message": "One-time reset link generated. Share this securely with the user; it will not be shown again.",
    }


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own admin account.",
        )

    record_audit_event(
        db,
        event_type="admin.user_deleted",
        user_id=admin.id,
        resource_type="user",
        resource_id=user.id,
        details={"deleted_email": user.email},
    )
    db.delete(user)
    db.commit()


@router.get("/reset-requests", response_model=list[PasswordResetRequestOut])
def list_reset_requests(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(PasswordResetRequest).order_by(PasswordResetRequest.created_at.desc()).limit(100)
    ).all()
    user_map = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    return [
        PasswordResetRequestOut(
            id=r.id,
            user_id=r.user_id,
            email=r.email,
            full_name=user_map.get(r.user_id, ""),
            note=r.note,
            status=r.status,
            expires_at=r.expires_at,
            handled_by=r.handled_by,
            created_at=r.created_at,
            used_at=r.used_at,
        )
        for r in rows
    ]


@router.post("/reset-requests/{req_id}/issue-token")
def issue_token_for_request(
    req_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    req = db.get(PasswordResetRequest, req_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reset request not found.")

    settings = get_settings()
    raw_token = secrets.token_urlsafe(24)
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
    )
    req.token_hash = _hash_token(raw_token)
    req.status = "approved"
    req.expires_at = expires_at
    req.handled_by = admin.id

    record_audit_event(
        db,
        event_type="admin.reset_token_issued",
        user_id=admin.id,
        resource_type="password_reset_request",
        resource_id=req.id,
        details={"target_email": req.email, "expires_minutes": settings.RESET_TOKEN_EXPIRE_MINUTES},
    )
    db.commit()
    return {
        "request_id": req.id,
        "user_email": req.email,
        "token": raw_token,
        "reset_path": f"/reset-password?token={raw_token}",
        "expires_at": expires_at.isoformat(),
        "expires_minutes": settings.RESET_TOKEN_EXPIRE_MINUTES,
        "message": "One-time reset link generated. Copy and send it to the user.",
    }


@router.post("/reset-requests/{req_id}/dismiss", response_model=PasswordResetRequestOut)
def dismiss_reset_request(
    req_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    req = db.get(PasswordResetRequest, req_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reset request not found.")
    req.status = "dismissed"
    req.handled_by = admin.id
    record_audit_event(
        db,
        event_type="admin.reset_request_dismissed",
        user_id=admin.id,
        resource_type="password_reset_request",
        resource_id=req.id,
        details={"target_email": req.email},
    )
    db.commit()
    db.refresh(req)
    user = db.get(User, req.user_id)
    return PasswordResetRequestOut(
        id=req.id,
        user_id=req.user_id,
        email=req.email,
        full_name=user.full_name if user else "",
        note=req.note,
        status=req.status,
        expires_at=req.expires_at,
        handled_by=req.handled_by,
        created_at=req.created_at,
        used_at=req.used_at,
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    event_type: str = Query(default="", max_length=80),
    user_id: str = Query(default="", max_length=36),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if event_type.strip():
        stmt = stmt.where(AuditLog.event_type == event_type.strip())
    if user_id.strip():
        stmt = stmt.where(AuditLog.user_id == user_id.strip())
    logs = db.scalars(stmt).all()
    user_emails = {u.id: u.email for u in db.scalars(select(User)).all()}
    return [
        AuditLogOut(
            id=entry.id,
            user_id=entry.user_id,
            user_email=user_emails.get(entry.user_id) if entry.user_id else None,
            event_type=entry.event_type,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            event_details_json=entry.event_details_json,
            created_at=entry.created_at,
        )
        for entry in logs
    ]
