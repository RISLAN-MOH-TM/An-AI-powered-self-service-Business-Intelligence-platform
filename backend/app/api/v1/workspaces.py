from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.dataset import Dataset
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceCreate, WorkspaceOut, WorkspaceUpdate
from app.services.audit import record_audit_event

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _get_owned_workspace(workspace_id: str, user: User, db: Session) -> Workspace:
    workspace = db.get(Workspace, workspace_id)
    if workspace is None or workspace.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found.",
        )
    return workspace


def _to_out(workspace: Workspace, db: Session) -> WorkspaceOut:
    count = (
        db.scalar(
            select(func.count(Dataset.id)).where(Dataset.workspace_id == workspace.id)
        )
        or 0
    )
    return WorkspaceOut(
        id=workspace.id,
        user_id=workspace.user_id,
        name=workspace.name,
        description=workspace.description,
        dataset_count=int(count),
        created_at=workspace.created_at,
    )


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Workspace)
        .where(Workspace.user_id == current_user.id)
        .order_by(Workspace.created_at.desc())
    ).all()
    return [_to_out(ws, db) for ws in rows]


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = Workspace(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
    )
    db.add(workspace)
    db.flush()
    record_audit_event(
        db,
        event_type="workspace.create",
        user_id=current_user.id,
        resource_type="workspace",
        resource_id=workspace.id,
        details={"name": workspace.name},
    )
    db.commit()
    db.refresh(workspace)
    return _to_out(workspace, db)


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = _get_owned_workspace(workspace_id, current_user, db)
    return _to_out(workspace, db)


@router.patch("/{workspace_id}", response_model=WorkspaceOut)
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = _get_owned_workspace(workspace_id, current_user, db)
    if payload.name is not None:
        workspace.name = payload.name.strip()
    if payload.description is not None:
        workspace.description = payload.description.strip()
    record_audit_event(
        db,
        event_type="workspace.update",
        user_id=current_user.id,
        resource_type="workspace",
        resource_id=workspace.id,
    )
    db.commit()
    db.refresh(workspace)
    return _to_out(workspace, db)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = _get_owned_workspace(workspace_id, current_user, db)
    record_audit_event(
        db,
        event_type="workspace.delete",
        user_id=current_user.id,
        resource_type="workspace",
        resource_id=workspace.id,
        details={"name": workspace.name},
    )
    db.delete(workspace)
    db.commit()
