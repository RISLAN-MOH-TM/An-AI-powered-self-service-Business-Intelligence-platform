from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.dataset import Dataset, DatasetColumn, DatasetVersion
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dataset import (
    DatasetDetailOut,
    DatasetPreviewOut,
    DatasetSummaryOut,
    SchemaConfirmRequest,
)
from app.services.audit import record_audit_event
from app.services.data_loader import (
    load_all_excel_sheets,
    load_dataframe_from_file,
    load_version_snapshot,
    resolve_storage_path,
    save_original_upload,
    write_version_snapshot,
)
from app.services.profiling import VALID_DATA_TYPES, VALID_SEMANTIC_ROLES, profile_dataframe

router = APIRouter(tags=["datasets"])


def get_owned_workspace(workspace_id: str, user: User, db: Session) -> Workspace:
    ws = db.get(Workspace, workspace_id)
    if ws is None or ws.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found.",
        )
    return ws


def get_owned_dataset(dataset_id: str, user: User, db: Session) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found.",
        )
    ws = db.get(Workspace, ds.workspace_id)
    if ws is None or ws.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found.",
        )
    return ds


def get_active_version(dataset: Dataset, db: Session) -> DatasetVersion:
    if dataset.active_version_id:
        version = db.get(DatasetVersion, dataset.active_version_id)
        if version is not None:
            return version
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Dataset has no active prepared snapshot.",
    )


def _refresh_columns_from_df(dataset: Dataset, df: pd.DataFrame, db: Session) -> None:
    existing_map = {c.column_name: c for c in dataset.columns}
    profiles = profile_dataframe(df)
    seen = set()

    for prof in profiles:
        name = prof["column_name"]
        seen.add(name)
        col = existing_map.get(name)
        if col is None:
            col = DatasetColumn(
                dataset_id=dataset.id,
                column_name=name,
                inferred_type=prof["inferred_type"],
                confirmed_type=None,
                semantic_role=prof["semantic_role"],
                description=prof["description"],
                profile_json=prof["profile_json"],
                is_confirmed=False,
            )
            db.add(col)
        else:
            col.inferred_type = prof["inferred_type"]
            col.profile_json = prof["profile_json"]
            if not col.is_confirmed:
                col.semantic_role = prof["semantic_role"]
                col.description = prof["description"]

    for old_name, old_col in existing_map.items():
        if old_name not in seen:
            db.delete(old_col)


@router.get("/workspaces/{workspace_id}/datasets", response_model=list[DatasetSummaryOut])
def list_datasets(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_workspace(workspace_id, current_user, db)
    rows = db.scalars(
        select(Dataset)
        .where(Dataset.workspace_id == workspace_id)
        .order_by(Dataset.created_at.desc())
    ).all()
    return [DatasetSummaryOut.model_validate(ds) for ds in rows]


@router.post(
    "/workspaces/{workspace_id}/datasets/upload",
    response_model=DatasetDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_dataset(
    workspace_id: str,
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    sheet_name: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_workspace(workspace_id, current_user, db)
    stored_path, file_type, safe_filename, sha256_hash = save_original_upload(file)

    try:
        df, selected_sheet = load_dataframe_from_file(stored_path, file_type, sheet_name)
    except HTTPException:
        stored_path.unlink(missing_ok=True)
        raise

    display_name = (name or Path(safe_filename).stem).strip()[:200] or "Untitled Dataset"
    dataset = Dataset(
        workspace_id=workspace_id,
        name=display_name,
        original_filename=safe_filename,
        original_path=str(stored_path),
        original_sha256=sha256_hash,
        file_type=file_type,
        sheet_name=selected_sheet,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        status="profiled",
    )
    db.add(dataset)
    db.flush()

    snapshot_path = write_version_snapshot(df, dataset.id, 1)
    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        snapshot_path=str(snapshot_path),
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        summary="Initial upload (original preserved separately)",
        created_by=current_user.id,
    )
    db.add(version)
    db.flush()
    dataset.active_version_id = version.id

    _refresh_columns_from_df(dataset, df, db)
    record_audit_event(
        db,
        event_type="dataset.upload",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={
            "filename": safe_filename,
            "file_type": file_type,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "sha256": sha256_hash,
        },
    )
    db.commit()
    db.refresh(dataset)
    return DatasetDetailOut.model_validate(dataset)


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailOut)
def get_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    return DatasetDetailOut.model_validate(dataset)


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    orig_path = resolve_storage_path(dataset.original_path)
    version_paths = [resolve_storage_path(v.snapshot_path) for v in dataset.versions]

    record_audit_event(
        db,
        event_type="dataset.delete",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"name": dataset.name},
    )
    db.delete(dataset)
    db.commit()

    orig_path.unlink(missing_ok=True)
    for vp in version_paths:
        vp.unlink(missing_ok=True)


@router.get("/datasets/{dataset_id}/preview", response_model=DatasetPreviewOut)
def preview_dataset(
    dataset_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    df = load_version_snapshot(version.snapshot_path)
    sliced = df.iloc[offset : offset + limit]
    rows = sliced.where(pd.notna(sliced), None).to_dict(orient="records")
    return DatasetPreviewOut(
        dataset_id=dataset.id,
        version_id=version.id,
        columns=[str(c) for c in df.columns],
        rows=rows,
        total_rows=int(len(df)),
        offset=offset,
        limit=limit,
    )


@router.post("/datasets/{dataset_id}/profile", response_model=DatasetDetailOut)
def reprofile_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    df = load_version_snapshot(version.snapshot_path)
    _refresh_columns_from_df(dataset, df, db)
    if dataset.status == "uploaded":
        dataset.status = "profiled"
    record_audit_event(
        db,
        event_type="dataset.profile",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
    )
    db.commit()
    db.refresh(dataset)
    return DatasetDetailOut.model_validate(dataset)


@router.post("/datasets/{dataset_id}/confirm-schema", response_model=DatasetDetailOut)
def confirm_schema(
    dataset_id: str,
    payload: SchemaConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    col_map = {c.column_name: c for c in dataset.columns}

    for item in payload.columns:
        if item.column_name not in col_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown column '{item.column_name}'.",
            )
        if item.confirmed_type not in VALID_DATA_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported data type '{item.confirmed_type}'.",
            )
        if item.semantic_role not in VALID_SEMANTIC_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported semantic role '{item.semantic_role}'.",
            )
        col = col_map[item.column_name]
        col.confirmed_type = item.confirmed_type
        col.semantic_role = item.semantic_role
        col.description = item.description.strip()
        col.is_confirmed = True

    if all(c.is_confirmed for c in dataset.columns):
        dataset.status = "schema_confirmed"

    record_audit_event(
        db,
        event_type="dataset.confirm_schema",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"confirmed_columns": len(payload.columns)},
    )
    db.commit()
    db.refresh(dataset)
    return DatasetDetailOut.model_validate(dataset)


@router.get("/datasets/{dataset_id}/sheets")
def list_dataset_sheets(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all worksheets available inside an uploaded Excel workbook."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    if dataset.file_type != "xlsx":
        return {"active_sheet": None, "sheets": []}
    orig_path = resolve_storage_path(dataset.original_path)
    if not orig_path.exists():
        return {"active_sheet": dataset.sheet_name, "sheets": []}
    loaded = load_all_excel_sheets(orig_path)
    return {
        "active_sheet": dataset.sheet_name,
        "sheets": [
            {
                "name": name,
                "row_count": int(len(df)),
                "column_count": int(len(df.columns)),
                "columns": [str(c) for c in df.columns],
            }
            for name, df in loaded.items()
        ],
    }


@router.post("/datasets/{dataset_id}/switch-sheet", response_model=DatasetDetailOut)
def switch_dataset_sheet(
    dataset_id: str,
    sheet_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Switch the active Excel sheet for profiling, quality checks, and forecasting."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    if dataset.file_type != "xlsx":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sheet switching is only supported for Excel (.xlsx) datasets.",
        )
    df, selected_sheet = load_dataframe_from_file(resolve_storage_path(dataset.original_path), "xlsx", sheet_name)
    next_ver_num = max((v.version_number for v in dataset.versions), default=0) + 1
    snapshot_path = write_version_snapshot(df, dataset.id, next_ver_num)
    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=next_ver_num,
        snapshot_path=str(snapshot_path),
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        summary=f"Switched active sheet to '{selected_sheet}'",
        created_by=current_user.id,
    )
    db.add(version)
    db.flush()
    dataset.active_version_id = version.id
    dataset.sheet_name = selected_sheet
    dataset.row_count = int(len(df))
    dataset.column_count = int(len(df.columns))
    dataset.status = "profiled"
    for col in list(dataset.columns):
        db.delete(col)
    db.flush()
    _refresh_columns_from_df(dataset, df, db)
    record_audit_event(
        db,
        event_type="dataset.switch_sheet",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"sheet_name": selected_sheet},
    )
    db.commit()
    db.refresh(dataset)
    return DatasetDetailOut.model_validate(dataset)
