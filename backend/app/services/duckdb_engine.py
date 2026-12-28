import threading
import time
import warnings
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from app.core.config import get_settings
from app.services.data_loader import resolve_storage_path
from app.services.sql_security import APPROVED_TABLE_NAME


def _coerce_for_analytics(df: pd.DataFrame, column_types: dict[str, str]) -> pd.DataFrame:
    """Cast columns to clean analytical types (DATE/INTEGER/DOUBLE) inside the DuckDB frame only."""
    out = df.copy()
    for col, logical_type in column_types.items():
        if col not in out.columns:
            continue
        if logical_type == "integer":
            out[col] = pd.to_numeric(out[col], errors="coerce").astype("Int64")
        elif logical_type == "float":
            out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
        elif logical_type in {"date", "datetime"}:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed = pd.to_datetime(out[col], errors="coerce", format="mixed")
            out[col] = parsed.dt.date if logical_type == "date" else parsed
        elif logical_type == "boolean":
            mapping = {"true": True, "false": False, "yes": True, "no": False, "1": True, "0": False}
            if out[col].dtype == "object" or pd.api.types.is_string_dtype(out[col]):
                out[col] = out[col].astype(str).str.strip().str.lower().map(mapping)
    return out


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            v = value.item()
            return None if pd.isna(v) else v
        except Exception:
            return str(value)
    if isinstance(value, float) and (pd.isna(value) or value != value):
        return None
    return value


def execute_readonly_duckdb_query(
    snapshot_path: str | Path,
    validated_sql: str,
    column_types: dict[str, str],
    max_rows: int | None = None,
    timeout_seconds: int | None = None,
    extra_tables: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any]:
    """Execute a pre-validated SELECT query inside an isolated, locked-down DuckDB instance."""
    settings = get_settings()
    row_cap = max_rows or settings.MAX_QUERY_ROWS
    timeout = timeout_seconds or settings.QUERY_TIMEOUT_SECONDS

    df = pd.read_parquet(resolve_storage_path(snapshot_path))
    typed_df = _coerce_for_analytics(df, column_types)

    conn = duckdb.connect(database=":memory:")
    timed_out = False

    def _interrupt() -> None:
        nonlocal timed_out
        timed_out = True
        try:
            conn.interrupt()
        except Exception:
            pass

    timer = threading.Timer(timeout, _interrupt)
    start = time.perf_counter()
    try:
        conn.register("_raw_snapshot", typed_df)
        conn.execute(f'CREATE VIEW "{APPROVED_TABLE_NAME}" AS SELECT * FROM _raw_snapshot')

        if extra_tables:
            for idx, (tbl_name, tbl_df) in enumerate(extra_tables.items()):
                safe_tbl = tbl_name.replace('"', '""')
                alias = f"_sheet_{idx}"
                # Normalize object columns safely so DuckDB registers mixed-type Excel sheets cleanly
                clean_sheet = tbl_df.copy()
                for col in clean_sheet.columns:
                    if clean_sheet[col].dtype == "object":
                        clean_sheet[col] = clean_sheet[col].apply(
                            lambda v: None if pd.isna(v) else str(v)
                        )
                conn.register(alias, clean_sheet)
                conn.execute(f'CREATE VIEW "{safe_tbl}" AS SELECT * FROM {alias}')

        # Restrict memory and disable external/filesystem access inside the query session
        for pragma_stmt in (
            "SET memory_limit = '512MB'",
            "SET threads = 2",
            "SET enable_external_access = false",
            "SET lock_configuration = true",
        ):
            try:
                conn.execute(pragma_stmt)
            except Exception:
                # Some DuckDB versions or builds handle individual settings differently
                pass

        timer.start()
        cursor = conn.execute(validated_sql)
        col_names = [desc[0] for desc in cursor.description] if cursor.description else []
        raw_rows = cursor.fetchmany(row_cap + 1)
        truncated = len(raw_rows) > row_cap
        raw_rows = raw_rows[:row_cap]
    except Exception as exc:
        if timed_out:
            raise TimeoutError(f"Query exceeded the {timeout}-second execution limit.") from exc
        raise RuntimeError(f"DuckDB execution error: {exc}") from exc
    finally:
        timer.cancel()
        try:
            conn.close()
        except Exception:
            pass

    elapsed_ms = int(round((time.perf_counter() - start) * 1000))
    rows = [
        {col: _json_safe(val) for col, val in zip(col_names, row)}
        for row in raw_rows
    ]
    return {
        "columns": col_names,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "latency_ms": elapsed_ms,
    }
