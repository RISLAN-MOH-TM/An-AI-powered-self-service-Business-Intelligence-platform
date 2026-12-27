from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.datasets import (
    _refresh_columns_from_df,
    get_active_version,
    get_owned_dataset,
)
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.dataset import CleaningAction, DatasetVersion, QualityIssue
from app.models.user import User
from app.schemas.quality import (
    CleaningActionOut,
    CleaningApplyOut,
    CleaningPreviewOut,
    CleaningRequest,
    QualityIssueOut,
    QualityReportOut,
)
from app.services.audit import record_audit_event
from app.services.cleaning import run_cleaning_action
from app.services.data_loader import load_version_snapshot, write_version_snapshot
from app.services.data_quality import assess_dataframe_quality

router = APIRouter(tags=["data-quality"])


@router.post("/datasets/{dataset_id}/quality-check", response_model=QualityReportOut)
def run_quality_check(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    df = load_version_snapshot(version.snapshot_path)

    column_meta = {
        c.column_name: {
            "expected_type": c.confirmed_type or c.inferred_type,
            "semantic_role": c.semantic_role,
        }
        for c in dataset.columns
    }
    report = assess_dataframe_quality(df, column_meta)

    # Replace open issues for the active version so re-running stays clean
    old_issues = db.scalars(
        select(QualityIssue).where(QualityIssue.dataset_id == dataset.id)
    ).all()
    for oi in old_issues:
        db.delete(oi)
    db.flush()

    persisted_issues = []
    for item in report["issues"]:
        issue = QualityIssue(
            dataset_id=dataset.id,
            version_id=version.id,
            column_name=item["column_name"],
            issue_type=item["issue_type"],
            severity=item["severity"],
            affected_count=item["affected_count"],
            details_json=item["details_json"],
            suggestion_json=item["suggestion_json"],
            status="open",
        )
        db.add(issue)
        persisted_issues.append(issue)

    record_audit_event(
        db,
        event_type="dataset.quality_check",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={
            "quality_score": report["quality_score"],
            "issue_count": len(persisted_issues),
            "validation_engine": report["validation_engine"],
        },
    )
    db.commit()
    for issue in persisted_issues:
        db.refresh(issue)

    return QualityReportOut(
        dataset_id=dataset.id,
        version_id=version.id,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        quality_score=report["quality_score"],
        score_formula=report["score_formula"],
        score_breakdown=report["score_breakdown"],
        validation_engine=report["validation_engine"],
        expectation_results=report["expectation_results"],
        issues=[QualityIssueOut.model_validate(i) for i in persisted_issues],
    )


@router.get("/datasets/{dataset_id}/quality-issues", response_model=list[QualityIssueOut])
def list_quality_issues(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    rows = db.scalars(
        select(QualityIssue)
        .where(QualityIssue.dataset_id == dataset.id)
        .order_by(QualityIssue.created_at.desc())
    ).all()
    return [QualityIssueOut.model_validate(r) for r in rows]


@router.post("/datasets/{dataset_id}/cleaning-preview", response_model=CleaningPreviewOut)
def preview_cleaning(
    dataset_id: str,
    payload: CleaningRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    df = load_version_snapshot(version.snapshot_path)
    _, meta = run_cleaning_action(df, payload.action_type, payload.column_name, payload.params)
    return CleaningPreviewOut(**meta)


@router.post("/datasets/{dataset_id}/cleaning-apply", response_model=CleaningApplyOut)
def apply_cleaning(
    dataset_id: str,
    payload: CleaningRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    current_version = get_active_version(dataset, db)
    df = load_version_snapshot(current_version.snapshot_path)

    cleaned_df, meta = run_cleaning_action(
        df, payload.action_type, payload.column_name, payload.params
    )

    max_ver = db.scalar(
        select(func.max(DatasetVersion.version_number)).where(
            DatasetVersion.dataset_id == dataset.id
        )
    ) or 0
    next_ver_num = int(max_ver) + 1
    snapshot_path = write_version_snapshot(cleaned_df, dataset.id, next_ver_num)

    new_version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=next_ver_num,
        snapshot_path=str(snapshot_path),
        row_count=int(len(cleaned_df)),
        column_count=int(len(cleaned_df.columns)),
        summary=meta["summary"],
        created_by=current_user.id,
    )
    db.add(new_version)
    db.flush()

    action = CleaningAction(
        dataset_id=dataset.id,
        from_version_id=current_version.id,
        to_version_id=new_version.id,
        action_type=payload.action_type,
        action_details_json={
            "column_name": payload.column_name,
            "params": payload.params,
            "affected_count": meta["affected_count"],
            "summary": meta["summary"],
        },
        approved_by=current_user.id,
    )
    db.add(action)

    dataset.active_version_id = new_version.id
    dataset.row_count = int(len(cleaned_df))
    dataset.status = "cleaned"
    _refresh_columns_from_df(dataset, cleaned_df, db)

    record_audit_event(
        db,
        event_type="dataset.cleaning_apply",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details=meta,
    )
    db.commit()
    db.refresh(action)
    return CleaningApplyOut(
        action=CleaningActionOut.model_validate(action),
        new_version_id=new_version.id,
        new_version_number=next_ver_num,
        row_count=int(len(cleaned_df)),
        summary=meta["summary"],
    )


@router.get("/datasets/{dataset_id}/cleaning-actions", response_model=list[CleaningActionOut])
def list_cleaning_actions(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    rows = db.scalars(
        select(CleaningAction)
        .where(CleaningAction.dataset_id == dataset.id)
        .order_by(CleaningAction.created_at.desc())
    ).all()
    return [CleaningActionOut.model_validate(r) for r in rows]


@router.post(
    "/datasets/{dataset_id}/cleaning-actions/{action_id}/undo",
    response_model=CleaningActionOut,
)
def undo_cleaning_action(
    dataset_id: str,
    action_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    action = db.get(CleaningAction, action_id)
    if action is None or action.dataset_id != dataset.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cleaning action not found.",
        )
    if action.is_reverted:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This cleaning action has already been undone.",
        )
    if dataset.active_version_id != action.to_version_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Undo most recent cleaning action first to maintain version history.",
        )

    previous_version = db.get(DatasetVersion, action.from_version_id)
    if previous_version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Previous dataset snapshot not found.",
        )

    df = load_version_snapshot(previous_version.snapshot_path)
    dataset.active_version_id = previous_version.id
    dataset.row_count = int(len(df))
    action.is_reverted = True
    _refresh_columns_from_df(dataset, df, db)

    record_audit_event(
        db,
        event_type="dataset.cleaning_undo",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"action_id": action.id, "restored_version": previous_version.version_number},
    )
    db.commit()
    db.refresh(action)
    return CleaningActionOut.model_validate(action)
