from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.datasets import get_owned_dataset
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.dashboard import DashboardWidget
from app.models.query import QueryHistory
from app.models.user import User

router = APIRouter(tags=["dashboards"])

ALLOWED_CHART_TYPES = {"bar", "hbar", "line", "pie", "scatter", "kpi", "table"}
ALLOWED_COL_SPANS = {4, 6, 12}


class WidgetCreateRequest(BaseModel):
    query_id: str
    title: Optional[str] = Field(default=None, max_length=200)
    chart_type: Optional[str] = None
    col_span: int = 6


class WidgetUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    chart_type: Optional[str] = None
    col_span: Optional[int] = None


class WidgetReorderRequest(BaseModel):
    widget_ids: list[str]


class WidgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    dataset_id: str
    query_id: str
    title: str
    chart_type: Optional[str] = None
    col_span: int
    position: int
    created_at: datetime
    question: str = ""


def _to_out(widget: DashboardWidget, question: str = "") -> WidgetOut:
    return WidgetOut(
        id=widget.id,
        workspace_id=widget.workspace_id,
        dataset_id=widget.dataset_id,
        query_id=widget.query_id,
        title=widget.title,
        chart_type=widget.chart_type,
        col_span=widget.col_span,
        position=widget.position,
        created_at=widget.created_at,
        question=question,
    )


def _validate_chart_type(chart_type: Optional[str]) -> Optional[str]:
    if chart_type is None or chart_type == "" or chart_type == "auto":
        return None
    cleaned = chart_type.strip().lower()
    if cleaned not in ALLOWED_CHART_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported chart_type '{chart_type}'.",
        )
    return cleaned


@router.get("/datasets/{dataset_id}/dashboard/widgets", response_model=list[WidgetOut])
def list_dashboard_widgets(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    rows = db.execute(
        select(DashboardWidget, QueryHistory.question)
        .join(QueryHistory, DashboardWidget.query_id == QueryHistory.id)
        .where(DashboardWidget.dataset_id == dataset.id)
        .order_by(DashboardWidget.position.asc(), DashboardWidget.created_at.asc())
    ).all()
    return [_to_out(w, q or "") for w, q in rows]


@router.post(
    "/datasets/{dataset_id}/dashboard/widgets",
    response_model=WidgetOut,
    status_code=status.HTTP_201_CREATED,
)
def pin_query_to_dashboard(
    dataset_id: str,
    payload: WidgetCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    query = db.get(QueryHistory, payload.query_id)
    if query is None or query.dataset_id != dataset.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved query not found for this dataset.",
        )
    if query.execution_status != "success" or not query.validated_sql:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only successful queries can be pinned to the dashboard.",
        )

    existing = db.scalar(
        select(DashboardWidget).where(
            DashboardWidget.dataset_id == dataset.id,
            DashboardWidget.query_id == query.id,
        )
    )
    if existing is not None:
        return _to_out(existing, query.question)

    col_span = payload.col_span if payload.col_span in ALLOWED_COL_SPANS else 6
    chart_type = _validate_chart_type(payload.chart_type)
    max_pos = db.scalar(
        select(func.max(DashboardWidget.position)).where(
            DashboardWidget.dataset_id == dataset.id
        )
    )
    next_pos = (max_pos + 1) if max_pos is not None else 0
    title = (payload.title or query.question or "Pinned chart").strip()[:200]

    widget = DashboardWidget(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        query_id=query.id,
        title=title,
        chart_type=chart_type,
        col_span=col_span,
        position=next_pos,
    )
    db.add(widget)
    db.commit()
    db.refresh(widget)
    return _to_out(widget, query.question)


@router.patch(
    "/datasets/{dataset_id}/dashboard/widgets/{widget_id}",
    response_model=WidgetOut,
)
def update_dashboard_widget(
    dataset_id: str,
    widget_id: str,
    payload: WidgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    widget = db.get(DashboardWidget, widget_id)
    if widget is None or widget.dataset_id != dataset.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dashboard widget not found.",
        )

    if payload.title is not None:
        cleaned_title = payload.title.strip()
        if not cleaned_title:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Widget title cannot be empty.",
            )
        widget.title = cleaned_title[:200]

    if "chart_type" in payload.model_fields_set:
        widget.chart_type = _validate_chart_type(payload.chart_type)

    if payload.col_span is not None:
        if payload.col_span not in ALLOWED_COL_SPANS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="col_span must be 4, 6, or 12.",
            )
        widget.col_span = payload.col_span

    db.commit()
    db.refresh(widget)
    query = db.get(QueryHistory, widget.query_id)
    return _to_out(widget, query.question if query else "")


@router.put("/datasets/{dataset_id}/dashboard/widgets/reorder", response_model=list[WidgetOut])
def reorder_dashboard_widgets(
    dataset_id: str,
    payload: WidgetReorderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    widgets = db.scalars(
        select(DashboardWidget).where(DashboardWidget.dataset_id == dataset.id)
    ).all()
    by_id = {w.id: w for w in widgets}

    pos = 0
    seen: set[str] = set()
    for wid in payload.widget_ids:
        if wid in by_id and wid not in seen:
            by_id[wid].position = pos
            seen.add(wid)
            pos += 1
    for w in sorted(widgets, key=lambda x: x.position):
        if w.id not in seen:
            w.position = pos
            pos += 1

    db.commit()
    rows = db.execute(
        select(DashboardWidget, QueryHistory.question)
        .join(QueryHistory, DashboardWidget.query_id == QueryHistory.id)
        .where(DashboardWidget.dataset_id == dataset.id)
        .order_by(DashboardWidget.position.asc(), DashboardWidget.created_at.asc())
    ).all()
    return [_to_out(w, q or "") for w, q in rows]


@router.delete(
    "/datasets/{dataset_id}/dashboard/widgets/{widget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unpin_dashboard_widget(
    dataset_id: str,
    widget_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    widget = db.get(DashboardWidget, widget_id)
    if widget is None or widget.dataset_id != dataset.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dashboard widget not found.",
        )
    db.delete(widget)
    db.commit()
