from pathlib import Path
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.datasets import get_active_version, get_owned_dataset
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.query import QueryHistory
from app.models.user import User
from app.schemas.query import (
    DatasetKpisOut,
    QueryHistoryOut,
    QueryRequest,
    QueryResultOut,
    SqlValidateRequest,
    SqlValidateResponse,
)
from app.services.audit import record_audit_event
from app.services.data_loader import load_all_excel_sheets, resolve_storage_path
from app.services.duckdb_engine import execute_readonly_duckdb_query
from app.services.llm import LLMProvider, get_provider_status
from app.services.sql_security import APPROVED_TABLE_NAME, validate_read_only_sql
from app.services.text_to_sql import generate_candidate_sql, suggest_questions_for_dataset
from app.services.visualisation import recommend_chart

router = APIRouter(tags=["queries"])


def _get_llm_override() -> LLMProvider | None:
    """Dependency hook so tests can inject a deterministic mock LLMProvider cleanly."""
    return None


@router.get("/llm/status")
def llm_status(_current_user: User = Depends(get_current_user)):
    return get_provider_status()


@router.post("/datasets/{dataset_id}/suggest-questions")
def suggest_dataset_questions(
    dataset_id: str,
    provider: str | None = None,
    model: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_override: LLMProvider | None = Depends(_get_llm_override),
):
    """Generate tailored business questions from the uploaded dataset's confirmed/inferred schema."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    columns_meta = [
        {
            "column_name": c.column_name,
            "inferred_type": c.inferred_type,
            "confirmed_type": c.confirmed_type,
            "semantic_role": c.semantic_role,
            "description": c.description,
            "profile_json": c.profile_json,
        }
        for c in dataset.columns
    ]
    extra_tables_schema = {}
    if dataset.file_type == "xlsx" and resolve_storage_path(dataset.original_path).exists():
        try:
            loaded_sheets = load_all_excel_sheets(resolve_storage_path(dataset.original_path))
            for sheet_name, sheet_df in loaded_sheets.items():
                extra_tables_schema[sheet_name] = [str(c) for c in sheet_df.columns]
        except Exception:
            extra_tables_schema = {}

    return suggest_questions_for_dataset(
        columns=columns_meta,
        dataset_name=dataset.name,
        provider_name=provider,
        model_name=model,
        provider_instance=llm_override,
        limit=5,
        extra_tables_schema=extra_tables_schema or None,
    )


@router.post("/datasets/{dataset_id}/query/validate", response_model=SqlValidateResponse)
def dry_run_validate_sql(
    dataset_id: str,
    payload: SqlValidateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    allowed_cols = [c.column_name for c in dataset.columns]
    settings = get_settings()
    result = validate_read_only_sql(
        payload.sql,
        allowed_columns=allowed_cols,
        approved_table=APPROVED_TABLE_NAME,
        max_rows=settings.MAX_QUERY_ROWS,
    )
    return SqlValidateResponse(
        valid=result.valid,
        safe_sql=result.safe_sql,
        reason=result.reason,
        code=result.code,
    )


@router.post("/datasets/{dataset_id}/query", response_model=QueryResultOut)
def ask_natural_language_query(
    dataset_id: str,
    payload: QueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_override: LLMProvider | None = Depends(_get_llm_override),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    settings = get_settings()

    columns_meta = [
        {
            "column_name": c.column_name,
            "inferred_type": c.inferred_type,
            "confirmed_type": c.confirmed_type,
            "semantic_role": c.semantic_role,
            "description": c.description,
            "profile_json": c.profile_json,
        }
        for c in dataset.columns
    ]
    allowed_cols = [c.column_name for c in dataset.columns]
    column_types = {
        c.column_name: (c.confirmed_type or c.inferred_type) for c in dataset.columns
    }

    # For multi-sheet Excel workbooks, expose every sheet safely for querying & JOINs
    extra_tables = {}
    extra_tables_schema = {}
    if dataset.file_type == "xlsx" and resolve_storage_path(dataset.original_path).exists():
        try:
            loaded_sheets = load_all_excel_sheets(resolve_storage_path(dataset.original_path))
            for sheet_name, sheet_df in loaded_sheets.items():
                extra_tables[sheet_name] = sheet_df
                extra_tables_schema[sheet_name] = [str(c) for c in sheet_df.columns]
        except Exception:
            extra_tables = {}
            extra_tables_schema = {}

    start_all = time.perf_counter()
    try:
        llm_res = generate_candidate_sql(
            question=payload.question,
            columns=columns_meta,
            business_context=payload.business_context,
            provider_name=payload.provider,
            model_name=payload.model,
            provider_instance=llm_override,
            extra_tables_schema=extra_tables_schema or None,
        )
    except Exception as exc:
        elapsed = int(round((time.perf_counter() - start_all) * 1000))
        safe_msg = (
            str(exc)
            if isinstance(exc, RuntimeError) and str(exc)
            else f"LLM provider error: {type(exc).__name__}. Check provider availability and configuration."
        )
        record = QueryHistory(
            workspace_id=dataset.workspace_id,
            dataset_id=dataset.id,
            question=payload.question,
            provider=payload.provider or settings.LLM_PROVIDER,
            model=payload.model or "",
            validation_status="skipped",
            execution_status="llm_error",
            latency_ms=elapsed,
            error_message=safe_msg,
        )
        db.add(record)
        record_audit_event(
            db,
            event_type="query.llm_error",
            user_id=current_user.id,
            resource_type="dataset",
            resource_id=dataset.id,
            details={"provider": record.provider},
        )
        db.commit()
        db.refresh(record)
        return QueryResultOut(
            query_id=record.id,
            question=payload.question,
            generated_sql=None,
            validated_sql=None,
            explanation="",
            provider=record.provider,
            model=record.model,
            validation_status="skipped",
            execution_status="llm_error",
            latency_ms=elapsed,
            error_message=safe_msg,
        )

    # Case 1: Model asked for clarification instead of inventing SQL
    if not llm_res.sql and llm_res.clarification_needed:
        elapsed = int(round((time.perf_counter() - start_all) * 1000))
        record = QueryHistory(
            workspace_id=dataset.workspace_id,
            dataset_id=dataset.id,
            question=payload.question,
            explanation=llm_res.explanation,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="clarification",
            execution_status="clarification_needed",
            latency_ms=elapsed,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return QueryResultOut(
            query_id=record.id,
            question=payload.question,
            generated_sql=None,
            validated_sql=None,
            explanation=llm_res.explanation,
            clarification_needed=llm_res.clarification_needed,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="clarification",
            execution_status="clarification_needed",
            latency_ms=elapsed,
        )

    # Case 2: Mandatory SQLGlot AST security validation
    val = validate_read_only_sql(
        llm_res.sql or "",
        allowed_columns=allowed_cols,
        approved_table=APPROVED_TABLE_NAME,
        max_rows=settings.MAX_QUERY_ROWS,
        allowed_tables=extra_tables_schema or None,
    )
    if not val.valid or not val.safe_sql:
        elapsed = int(round((time.perf_counter() - start_all) * 1000))
        record = QueryHistory(
            workspace_id=dataset.workspace_id,
            dataset_id=dataset.id,
            question=payload.question,
            generated_sql=llm_res.sql,
            explanation=llm_res.explanation,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="rejected",
            execution_status="blocked",
            latency_ms=elapsed,
            error_message=val.reason,
        )
        db.add(record)
        record_audit_event(
            db,
            event_type="query.blocked",
            user_id=current_user.id,
            resource_type="dataset",
            resource_id=dataset.id,
            details={"reason": val.reason, "code": val.code, "provider": llm_res.provider},
        )
        db.commit()
        db.refresh(record)
        return QueryResultOut(
            query_id=record.id,
            question=payload.question,
            generated_sql=llm_res.sql,
            validated_sql=None,
            explanation=llm_res.explanation,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="rejected",
            execution_status="blocked",
            latency_ms=elapsed,
            error_message=f"Blocked by SQL security validator: {val.reason}",
        )

    # Case 3: Isolated read-only DuckDB execution
    try:
        exec_res = execute_readonly_duckdb_query(
            snapshot_path=version.snapshot_path,
            validated_sql=val.safe_sql,
            column_types=column_types,
            max_rows=settings.MAX_QUERY_ROWS,
            timeout_seconds=settings.QUERY_TIMEOUT_SECONDS,
            extra_tables=extra_tables or None,
        )
    except Exception as exc:
        elapsed = int(round((time.perf_counter() - start_all) * 1000))
        err_text = "Query timed out." if isinstance(exc, TimeoutError) else "Query execution failed on dataset."
        record = QueryHistory(
            workspace_id=dataset.workspace_id,
            dataset_id=dataset.id,
            question=payload.question,
            generated_sql=llm_res.sql,
            validated_sql=val.safe_sql,
            explanation=llm_res.explanation,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="approved",
            execution_status="failed",
            latency_ms=elapsed,
            error_message=err_text,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return QueryResultOut(
            query_id=record.id,
            question=payload.question,
            generated_sql=llm_res.sql,
            validated_sql=val.safe_sql,
            explanation=llm_res.explanation,
            provider=llm_res.provider,
            model=llm_res.model,
            validation_status="approved",
            execution_status="failed",
            latency_ms=elapsed,
            error_message=err_text,
        )

    elapsed = int(round((time.perf_counter() - start_all) * 1000))
    column_roles = {c.column_name: c.semantic_role for c in dataset.columns}
    chart = recommend_chart(exec_res["columns"], exec_res["rows"], payload.question, column_roles=column_roles)

    record = QueryHistory(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        question=payload.question,
        generated_sql=llm_res.sql,
        validated_sql=val.safe_sql,
        explanation=llm_res.explanation,
        provider=llm_res.provider,
        model=llm_res.model,
        validation_status="approved",
        execution_status="success",
        row_count=exec_res["row_count"],
        latency_ms=elapsed,
    )
    db.add(record)
    record_audit_event(
        db,
        event_type="query.executed",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"row_count": exec_res["row_count"], "latency_ms": elapsed, "provider": llm_res.provider},
    )
    db.commit()
    db.refresh(record)

    return QueryResultOut(
        query_id=record.id,
        question=payload.question,
        generated_sql=llm_res.sql,
        validated_sql=val.safe_sql,
        explanation=llm_res.explanation,
        provider=llm_res.provider,
        model=llm_res.model,
        validation_status="approved",
        execution_status="success",
        columns=exec_res["columns"],
        rows=exec_res["rows"],
        row_count=exec_res["row_count"],
        truncated=exec_res["truncated"],
        latency_ms=elapsed,
        chart=chart,
    )


@router.get("/datasets/{dataset_id}/queries", response_model=list[QueryHistoryOut])
def list_query_history(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    rows = db.scalars(
        select(QueryHistory)
        .where(QueryHistory.dataset_id == dataset.id)
        .order_by(QueryHistory.created_at.desc())
        .limit(100)
    ).all()
    return [QueryHistoryOut.model_validate(r) for r in rows]


@router.get("/datasets/{dataset_id}/queries/{query_id}", response_model=QueryResultOut)
def get_saved_query_result(
    dataset_id: str,
    query_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Restore a saved query from history — re-runs approved read-only SQL in DuckDB (no LLM call)."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    record = db.get(QueryHistory, query_id)
    if record is None or record.dataset_id != dataset.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query history item not found.",
        )

    if record.execution_status != "success" or not record.validated_sql:
        return QueryResultOut(
            query_id=record.id,
            question=record.question,
            generated_sql=record.generated_sql,
            validated_sql=record.validated_sql,
            explanation=record.explanation,
            provider=record.provider,
            model=record.model,
            validation_status=record.validation_status,
            execution_status=record.execution_status,
            latency_ms=record.latency_ms,
            error_message=record.error_message,
        )

    version = get_active_version(dataset, db)
    settings = get_settings()
    column_types = {
        c.column_name: (c.confirmed_type or c.inferred_type) for c in dataset.columns
    }
    extra_tables = {}
    if dataset.file_type == "xlsx" and resolve_storage_path(dataset.original_path).exists():
        try:
            extra_tables = load_all_excel_sheets(resolve_storage_path(dataset.original_path))
        except Exception:
            extra_tables = {}

    try:
        exec_res = execute_readonly_duckdb_query(
            snapshot_path=version.snapshot_path,
            validated_sql=record.validated_sql,
            column_types=column_types,
            max_rows=settings.MAX_QUERY_ROWS,
            timeout_seconds=settings.QUERY_TIMEOUT_SECONDS,
            extra_tables=extra_tables or None,
        )
    except Exception:
        return QueryResultOut(
            query_id=record.id,
            question=record.question,
            generated_sql=record.generated_sql,
            validated_sql=record.validated_sql,
            explanation=record.explanation,
            provider=record.provider,
            model=record.model,
            validation_status=record.validation_status,
            execution_status="failed",
            latency_ms=record.latency_ms,
            error_message="Saved SQL could not be re-executed on the current dataset version.",
        )

    column_roles = {c.column_name: c.semantic_role for c in dataset.columns}
    chart = recommend_chart(exec_res["columns"], exec_res["rows"], record.question, column_roles=column_roles)
    return QueryResultOut(
        query_id=record.id,
        question=record.question,
        generated_sql=record.generated_sql,
        validated_sql=record.validated_sql,
        explanation=record.explanation,
        provider=record.provider,
        model=record.model,
        validation_status=record.validation_status,
        execution_status="success",
        columns=exec_res["columns"],
        rows=exec_res["rows"],
        row_count=exec_res["row_count"],
        truncated=exec_res["truncated"],
        latency_ms=exec_res["latency_ms"],
        chart=chart,
    )


@router.get("/datasets/{dataset_id}/duckdb/catalog")
def get_duckdb_catalog(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all DuckDB views, columns, types, and sandbox settings for this dataset."""
    import duckdb as _duckdb

    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    settings = get_settings()

    type_map = {
        "integer": "BIGINT",
        "float": "DOUBLE",
        "boolean": "BOOLEAN",
        "date": "DATE",
        "datetime": "TIMESTAMP",
        "categorical": "VARCHAR",
        "text": "VARCHAR",
    }

    views: list[dict] = [
        {
            "name": APPROVED_TABLE_NAME,
            "kind": "active_snapshot",
            "row_count": int(dataset.row_count),
            "column_count": int(dataset.column_count),
            "columns": [
                {
                    "name": c.column_name,
                    "logical_type": c.confirmed_type or c.inferred_type,
                    "duckdb_type": type_map.get(c.confirmed_type or c.inferred_type, "VARCHAR"),
                }
                for c in dataset.columns
            ],
        }
    ]

    if dataset.file_type == "xlsx" and resolve_storage_path(dataset.original_path).exists():
        try:
            loaded_sheets = load_all_excel_sheets(resolve_storage_path(dataset.original_path))
            for sheet_name, sheet_df in loaded_sheets.items():
                views.append(
                    {
                        "name": sheet_name,
                        "kind": "excel_sheet",
                        "row_count": int(len(sheet_df)),
                        "column_count": int(len(sheet_df.columns)),
                        "columns": [
                            {
                                "name": str(col),
                                "logical_type": str(sheet_df[col].dtype),
                                "duckdb_type": (
                                    "BIGINT"
                                    if "int" in str(sheet_df[col].dtype)
                                    else "DOUBLE"
                                    if "float" in str(sheet_df[col].dtype)
                                    else "BOOLEAN"
                                    if "bool" in str(sheet_df[col].dtype)
                                    else "VARCHAR"
                                ),
                            }
                            for col in sheet_df.columns
                        ],
                    }
                )
        except Exception:
            pass

    return {
        "engine": "DuckDB",
        "version": getattr(_duckdb, "__version__", "unknown"),
        "mode": "isolated :memory: (read-only)",
        "external_access": False,
        "memory_limit": "512MB",
        "max_rows": settings.MAX_QUERY_ROWS,
        "timeout_seconds": settings.QUERY_TIMEOUT_SECONDS,
        "snapshot_version": version.version_number,
        "views": views,
    }


@router.post("/datasets/{dataset_id}/duckdb/sql")
def run_duckdb_explorer_sql(
    dataset_id: str,
    payload: SqlValidateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute a direct SQL query from the DuckDB Explorer through the exact same SQLGlot read-only guard."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    settings = get_settings()

    allowed_cols = [c.column_name for c in dataset.columns]
    column_types = {
        c.column_name: (c.confirmed_type or c.inferred_type) for c in dataset.columns
    }
    extra_tables = {}
    extra_tables_schema = {}
    if dataset.file_type == "xlsx" and resolve_storage_path(dataset.original_path).exists():
        try:
            loaded_sheets = load_all_excel_sheets(resolve_storage_path(dataset.original_path))
            for sheet_name, sheet_df in loaded_sheets.items():
                extra_tables[sheet_name] = sheet_df
                extra_tables_schema[sheet_name] = [str(c) for c in sheet_df.columns]
        except Exception:
            extra_tables = {}
            extra_tables_schema = {}

    val = validate_read_only_sql(
        payload.sql,
        allowed_columns=allowed_cols,
        approved_table=APPROVED_TABLE_NAME,
        max_rows=settings.MAX_QUERY_ROWS,
        allowed_tables=extra_tables_schema or None,
    )
    if not val.valid or not val.safe_sql:
        record_audit_event(
            db,
            event_type="duckdb_explorer.blocked",
            user_id=current_user.id,
            resource_type="dataset",
            resource_id=dataset.id,
            details={"reason": val.reason, "code": val.code},
        )
        db.commit()
        return {
            "validation_status": "rejected",
            "execution_status": "blocked",
            "validated_sql": None,
            "reason": val.reason,
            "code": val.code,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "latency_ms": 0,
        }

    try:
        exec_res = execute_readonly_duckdb_query(
            snapshot_path=version.snapshot_path,
            validated_sql=val.safe_sql,
            column_types=column_types,
            max_rows=settings.MAX_QUERY_ROWS,
            timeout_seconds=settings.QUERY_TIMEOUT_SECONDS,
            extra_tables=extra_tables or None,
        )
    except Exception as exc:
        err_msg = "Query timed out." if isinstance(exc, TimeoutError) else "Query execution failed on dataset."
        return {
            "validation_status": "approved",
            "execution_status": "failed",
            "validated_sql": val.safe_sql,
            "reason": err_msg,
            "code": "execution_error",
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "latency_ms": 0,
        }

    record_audit_event(
        db,
        event_type="duckdb_explorer.executed",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"row_count": exec_res["row_count"], "latency_ms": exec_res["latency_ms"]},
    )
    db.commit()
    return {
        "validation_status": "approved",
        "execution_status": "success",
        "validated_sql": val.safe_sql,
        "reason": "Query executed safely in read-only DuckDB.",
        "code": "ok",
        **exec_res,
    }


@router.get("/datasets/{dataset_id}/kpis", response_model=DatasetKpisOut)
def get_dataset_kpis(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compute role-aware Business KPIs directly through DuckDB (works for retail & non-retail datasets)."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    column_types = {c.column_name: (c.confirmed_type or c.inferred_type) for c in dataset.columns}
    role_map = {c.semantic_role: c.column_name for c in dataset.columns}

    kpis: list[dict] = [
        {"label": "Total Records", "value": int(dataset.row_count), "format": "integer"},
        {"label": "Columns", "value": int(dataset.column_count), "format": "integer"},
    ]

    def _safe_ident(name: str) -> str:
        return '"' + name.replace('"', '""') + '"'

    try:
        if "revenue" in role_map and column_types.get(role_map["revenue"]) in {"integer", "float"}:
            col_q = _safe_ident(role_map["revenue"])
            res = execute_readonly_duckdb_query(
                version.snapshot_path,
                f"SELECT ROUND(SUM({col_q}), 2) AS total_val, ROUND(AVG({col_q}), 2) AS avg_val FROM {APPROVED_TABLE_NAME}",
                column_types,
            )
            if res["rows"]:
                row = res["rows"][0]
                if row.get("total_val") is not None:
                    kpis.append({"label": f"Total {role_map['revenue']}", "value": row["total_val"], "format": "currency"})
                if row.get("avg_val") is not None:
                    kpis.append({"label": f"Avg {role_map['revenue']}", "value": row["avg_val"], "format": "currency"})

        if "quantity" in role_map and column_types.get(role_map["quantity"]) in {"integer", "float"}:
            col_q = _safe_ident(role_map["quantity"])
            res = execute_readonly_duckdb_query(
                version.snapshot_path,
                f"SELECT SUM({col_q}) AS total_qty FROM {APPROVED_TABLE_NAME}",
                column_types,
            )
            if res["rows"] and res["rows"][0].get("total_qty") is not None:
                kpis.append({"label": f"Total {role_map['quantity']}", "value": res["rows"][0]["total_qty"], "format": "integer"})

        if "stock_quantity" in role_map and column_types.get(role_map["stock_quantity"]) in {"integer", "float"}:
            col_q = _safe_ident(role_map["stock_quantity"])
            res = execute_readonly_duckdb_query(
                version.snapshot_path,
                f"SELECT SUM({col_q}) AS total_stock FROM {APPROVED_TABLE_NAME}",
                column_types,
            )
            if res["rows"] and res["rows"][0].get("total_stock") is not None:
                kpis.append({"label": f"Total {role_map['stock_quantity']}", "value": res["rows"][0]["total_stock"], "format": "integer"})

        for role in ("product", "category", "region"):
            if role in role_map:
                col_q = _safe_ident(role_map[role])
                res = execute_readonly_duckdb_query(
                    version.snapshot_path,
                    f"SELECT COUNT(DISTINCT {col_q}) AS distinct_cnt FROM {APPROVED_TABLE_NAME}",
                    column_types,
                )
                if res["rows"] and res["rows"][0].get("distinct_cnt") is not None:
                    kpis.append({"label": f"Unique {role_map[role]}", "value": int(res["rows"][0]["distinct_cnt"]), "format": "integer"})
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not compute dataset KPIs.",
        ) from exc

    return DatasetKpisOut(
        dataset_id=dataset.id,
        row_count=int(dataset.row_count),
        column_count=int(dataset.column_count),
        kpis=kpis[:6],
    )


@router.get("/datasets/{dataset_id}/overview-charts")
def get_dataset_overview_charts(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compute real BI Overview charts (trend line + up to 2 category breakdown bars) via DuckDB."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    column_types = {c.column_name: (c.confirmed_type or c.inferred_type) for c in dataset.columns}

    def _q(name: str) -> str:
        return '"' + name.replace('"', '""') + '"'

    date_cols = [
        c.column_name
        for c in dataset.columns
        if c.semantic_role == "date" or (c.confirmed_type or c.inferred_type) in {"date", "datetime"}
    ]
    num_cols = [
        c.column_name
        for c in dataset.columns
        if (c.confirmed_type or c.inferred_type) in {"integer", "float"}
        and c.semantic_role != "identifier"
    ]
    # Prefer revenue/sales/amount if present
    preferred_num = next(
        (c.column_name for c in dataset.columns if c.semantic_role == "revenue" and c.column_name in num_cols),
        num_cols[0] if num_cols else None,
    )
    cat_cols = [
        c.column_name
        for c in dataset.columns
        if (c.confirmed_type or c.inferred_type) in {"categorical", "text", "boolean"}
        and c.semantic_role != "identifier"
        and 2 <= int((c.profile_json or {}).get("unique_count", 0)) <= 40
    ]

    trend = None
    breakdowns: list[dict] = []

    try:
        if date_cols:
            dcol = _q(date_cols[0])
            if preferred_num:
                ncol = _q(preferred_num)
                metric_expr = f"ROUND(SUM({ncol}), 2)"
                metric_label = f"Total {preferred_num}"
            else:
                metric_expr = "COUNT(*)"
                metric_label = "Record count"
            sql_trend = (
                f"SELECT STRFTIME({dcol}, '%Y-%m') AS period, {metric_expr} AS value "
                f"FROM {APPROVED_TABLE_NAME} "
                f"WHERE {dcol} IS NOT NULL "
                f"GROUP BY period ORDER BY period"
            )
            res = execute_readonly_duckdb_query(version.snapshot_path, sql_trend, column_types)
            if res["rows"] and len(res["rows"]) >= 2:
                trend = {
                    "title": f"{metric_label} by month",
                    "subtitle": f"Grouped by {date_cols[0]}",
                    "x_key": "period",
                    "y_key": "value",
                    "metric_label": metric_label,
                    "rows": res["rows"],
                }
            else:
                sql_day = (
                    f"SELECT CAST({dcol} AS VARCHAR) AS period, {metric_expr} AS value "
                    f"FROM {APPROVED_TABLE_NAME} "
                    f"WHERE {dcol} IS NOT NULL "
                    f"GROUP BY period ORDER BY period LIMIT 60"
                )
                res_day = execute_readonly_duckdb_query(version.snapshot_path, sql_day, column_types)
                if res_day["rows"] and len(res_day["rows"]) >= 2:
                    trend = {
                        "title": f"{metric_label} over time",
                        "subtitle": f"Grouped by {date_cols[0]}",
                        "x_key": "period",
                        "y_key": "value",
                        "metric_label": metric_label,
                        "rows": res_day["rows"],
                    }

        for cat_name in cat_cols[:2]:
            ccol = _q(cat_name)
            if preferred_num:
                ncol = _q(preferred_num)
                metric_expr = f"ROUND(SUM({ncol}), 2)"
                metric_label = preferred_num
            else:
                metric_expr = "COUNT(*)"
                metric_label = "Records"
            sql_cat = (
                f"SELECT COALESCE(CAST({ccol} AS VARCHAR), 'Blank') AS label, {metric_expr} AS value "
                f"FROM {APPROVED_TABLE_NAME} "
                f"GROUP BY label ORDER BY value DESC LIMIT 8"
            )
            res_cat = execute_readonly_duckdb_query(version.snapshot_path, sql_cat, column_types)
            if res_cat["rows"]:
                breakdowns.append(
                    {
                        "title": f"{metric_label} by {cat_name}",
                        "subtitle": "Top 8 groups",
                        "metric_label": metric_label,
                        "rows": res_cat["rows"],
                    }
                )
    except Exception:
        pass

    return {"trend": trend, "breakdowns": breakdowns}
