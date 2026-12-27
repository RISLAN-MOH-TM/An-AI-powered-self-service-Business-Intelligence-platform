import warnings
from typing import Any, Optional

import pandas as pd
from fastapi import HTTPException, status

SUPPORTED_ACTIONS = {
    "drop_duplicates",
    "fill_missing_median",
    "fill_missing_value",
    "drop_missing_rows",
    "trim_and_standardise_case",
    "parse_dates_iso",
    "coerce_numeric",
    "filter_negative_values",
}


def _missing_mask(series: pd.Series) -> pd.Series:
    if series.dtype == "object" or pd.api.types.is_string_dtype(series):
        return series.isna() | (series.astype(str).str.strip() == "")
    return series.isna()


def _require_column(df: pd.DataFrame, column_name: Optional[str]) -> str:
    if not column_name or column_name not in df.columns:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A valid column_name is required (got '{column_name}').",
        )
    return column_name


def run_cleaning_action(
    df: pd.DataFrame,
    action_type: str,
    column_name: Optional[str] = None,
    params: Optional[dict[str, Any]] = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply a cleaning action to a copy of df and return (cleaned_df, preview_metadata)."""
    if action_type not in SUPPORTED_ACTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported cleaning action '{action_type}'.",
        )

    params = params or {}
    working = df.copy()
    rows_before = len(working)
    sample_changes: list[dict[str, Any]] = []
    affected_count = 0
    summary = ""

    if action_type == "drop_duplicates":
        dup_mask = working.duplicated()
        affected_count = int(dup_mask.sum())
        for idx in working[dup_mask].index[:10]:
            sample_changes.append({"row": int(idx), "change": "Removed exact duplicate row"})
        working = working[~dup_mask].reset_index(drop=True)
        summary = f"Removed {affected_count} duplicate row(s)."

    elif action_type == "fill_missing_median":
        col = _require_column(working, column_name)
        mask = _missing_mask(working[col])
        nums = pd.to_numeric(working.loc[~mask, col], errors="coerce").dropna()
        if nums.empty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Column '{col}' has no valid numeric values to compute a median.",
            )
        median_val = round(float(nums.median()), 4)
        affected_count = int(mask.sum())
        for idx in working[mask].index[:10]:
            sample_changes.append({"row": int(idx), "before": None, "after": median_val})
        working.loc[mask, col] = str(median_val) if working[col].dtype == "object" else median_val
        summary = f"Filled {affected_count} missing value(s) in '{col}' with median ({median_val})."

    elif action_type == "fill_missing_value":
        col = _require_column(working, column_name)
        fill_val = params.get("value", "Unknown")
        mask = _missing_mask(working[col])
        affected_count = int(mask.sum())
        for idx in working[mask].index[:10]:
            sample_changes.append({"row": int(idx), "before": None, "after": fill_val})
        working.loc[mask, col] = fill_val
        summary = f"Filled {affected_count} missing value(s) in '{col}' with '{fill_val}'."

    elif action_type == "drop_missing_rows":
        col = _require_column(working, column_name)
        mask = _missing_mask(working[col])
        affected_count = int(mask.sum())
        for idx in working[mask].index[:10]:
            sample_changes.append({"row": int(idx), "change": f"Removed row with missing '{col}'"})
        working = working[~mask].reset_index(drop=True)
        summary = f"Dropped {affected_count} row(s) missing '{col}'."

    elif action_type == "trim_and_standardise_case":
        col = _require_column(working, column_name)
        case_mode = params.get("case", "title")
        mask = ~_missing_mask(working[col])
        for idx in working[mask].index:
            before = str(working.at[idx, col])
            after = before.strip()
            if case_mode == "title":
                after = after.title()
            elif case_mode == "lower":
                after = after.lower()
            elif case_mode == "upper":
                after = after.upper()
            if before != after:
                affected_count += 1
                if len(sample_changes) < 10:
                    sample_changes.append({"row": int(idx), "before": before, "after": after})
                working.at[idx, col] = after
        summary = f"Standardised {affected_count} value(s) in '{col}' (trim + {case_mode})."

    elif action_type == "parse_dates_iso":
        col = _require_column(working, column_name)
        on_error = params.get("on_error", "keep")
        mask = ~_missing_mask(working[col])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(working.loc[mask, col].astype(str).str.strip(), errors="coerce", format="mixed")
        for idx in parsed.index:
            before = str(working.at[idx, col])
            dt_val = parsed.at[idx]
            if pd.notna(dt_val):
                after = dt_val.date().isoformat()
                if before != after:
                    affected_count += 1
                    if len(sample_changes) < 10:
                        sample_changes.append({"row": int(idx), "before": before, "after": after})
                working.at[idx, col] = after
            elif on_error == "null":
                affected_count += 1
                if len(sample_changes) < 10:
                    sample_changes.append({"row": int(idx), "before": before, "after": None})
                working.at[idx, col] = None
        summary = f"Standardised {affected_count} date value(s) in '{col}' to YYYY-MM-DD."

    elif action_type == "coerce_numeric":
        col = _require_column(working, column_name)
        mask = ~_missing_mask(working[col])
        parsed = pd.to_numeric(working.loc[mask, col], errors="coerce")
        for idx in parsed.index:
            if pd.isna(parsed.at[idx]):
                before = working.at[idx, col]
                affected_count += 1
                if len(sample_changes) < 10:
                    sample_changes.append({"row": int(idx), "before": str(before), "after": None})
                working.at[idx, col] = None
        summary = f"Replaced {affected_count} invalid numeric value(s) in '{col}' with blank."

    elif action_type == "filter_negative_values":
        col = _require_column(working, column_name)
        mode = params.get("mode", "null")
        nums = pd.to_numeric(working[col], errors="coerce")
        neg_mask = nums.notna() & (nums < 0)
        affected_count = int(neg_mask.sum())
        if mode == "drop":
            for idx in working[neg_mask].index[:10]:
                sample_changes.append({"row": int(idx), "before": str(working.at[idx, col]), "change": "Row removed"})
            working = working[~neg_mask].reset_index(drop=True)
            summary = f"Removed {affected_count} row(s) with negative values in '{col}'."
        else:
            for idx in working[neg_mask].index[:10]:
                sample_changes.append({"row": int(idx), "before": str(working.at[idx, col]), "after": None})
            working.loc[neg_mask, col] = None
            summary = f"Replaced {affected_count} negative value(s) in '{col}' with blank."

    meta = {
        "action_type": action_type,
        "column_name": column_name,
        "affected_count": affected_count,
        "rows_before": rows_before,
        "rows_after": len(working),
        "reversible": True,
        "summary": summary,
        "sample_changes": sample_changes,
    }
    return working, meta
