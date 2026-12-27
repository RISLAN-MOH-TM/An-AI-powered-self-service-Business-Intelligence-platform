import re
import warnings
from typing import Any

import pandas as pd

ROLE_KEYWORDS: list[tuple[str, list[str], str]] = [
    ("date", ["date", "timestamp", "time", "day", "month", "year", "created_at", "order_date"], "Date or timestamp of the record."),
    ("revenue", ["revenue", "sales", "amount", "total", "turnover", "gmv", "income"], "Sales or revenue monetary amount."),
    ("unit_price", ["unit_price", "price", "cost", "rate", "unit_cost"], "Price or cost per single unit."),
    ("stock_quantity", ["stock", "on_hand", "inventory", "reorder"], "Current inventory or reorder quantity."),
    ("quantity", ["qty", "quantity", "units", "volume", "count", "sold"], "Number of units sold or recorded."),
    ("product", ["product", "item", "sku", "goods", "article", "merchandise"], "Product or item name."),
    ("category", ["category", "dept", "department", "segment", "type", "group", "class"], "Grouping category for analysis."),
    ("region", ["region", "city", "branch", "store", "country", "area", "zone", "warehouse", "location"], "Geographical area, branch, or warehouse."),
    ("customer", ["customer", "client", "buyer", "account", "member", "user"], "Customer reference or segment."),
    ("identifier", ["id", "code", "invoice", "order_no", "number", "ref", "sku"], "Unique or referencing identifier."),
]

VALID_SEMANTIC_ROLES = {role for role, _, _ in ROLE_KEYWORDS} | {"other"}
VALID_DATA_TYPES = {"integer", "float", "boolean", "date", "datetime", "categorical", "text"}


def _safe_scalar(val: Any) -> Any:
    if pd.isna(val):
        return None
    if isinstance(val, (pd.Timestamp,)):
        return val.isoformat()
    if hasattr(val, "item"):
        try:
            return val.item()
        except Exception:
            return str(val)
    return val


def _looks_like_date_series(series: pd.Series) -> bool:
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if non_null.empty:
        return False
    sample = non_null.head(200)
    # Require date-like separators so pure numbers aren't parsed as epoch timestamps
    has_date_chars = sample.str.contains(r"[-/]|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec", case=False, regex=True).mean()
    if has_date_chars < 0.7:
        return False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return float(parsed.notna().mean()) >= 0.75


def infer_column_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "float"

    non_null = series.dropna()
    if non_null.empty:
        return "text"

    # Try checking string-encoded numbers / dates without mutating data
    as_str = non_null.astype(str).str.strip()
    as_str = as_str[as_str != ""]
    if as_str.empty:
        return "text"

    lowered = set(as_str.str.lower().unique())
    if lowered.issubset({"true", "false", "yes", "no", "0", "1"}) and len(lowered) <= 2:
        return "boolean"

    numeric_attempt = pd.to_numeric(as_str, errors="coerce")
    if float(numeric_attempt.notna().mean()) >= 0.85:
        valid = numeric_attempt.dropna()
        if not valid.empty and ((valid % 1) == 0).all():
            return "integer"
        return "float"

    if _looks_like_date_series(as_str):
        return "date"

    unique_ratio = as_str.nunique() / max(len(as_str), 1)
    if as_str.nunique() <= 30 or unique_ratio <= 0.25:
        return "categorical"
    return "text"


def suggest_semantic_role(column_name: str, inferred_type: str, series: pd.Series) -> tuple[str, str, str]:
    """Return (semantic_role, description, confidence)."""
    normalised = re.sub(r"[^a-z0-9]+", "_", column_name.strip().lower()).strip("_")

    # Strong pattern match on column name
    for role, keywords, default_desc in ROLE_KEYWORDS:
        if role == "date" and inferred_type not in {"date", "datetime", "text", "categorical"}:
            continue
        if role in {"revenue", "unit_price", "quantity", "stock_quantity"} and inferred_type not in {"integer", "float", "text"}:
            continue
        for kw in keywords:
            if normalised == kw or normalised.endswith(f"_{kw}") or normalised.startswith(f"{kw}_") or kw in normalised:
                # Prefer stock_quantity over quantity if stock keyword present
                confidence = "high" if normalised == kw or normalised.endswith(f"_{kw}") else "medium"
                return role, default_desc, confidence

    # Type-based fallback suggestions
    if inferred_type in {"date", "datetime"}:
        return "date", "Detected date/time column.", "medium"
    if inferred_type == "integer" and series.nunique(dropna=True) == len(series.dropna()) and len(series.dropna()) > 5:
        return "identifier", "Unique numeric identifier candidate.", "low"
    if inferred_type == "categorical":
        return "category", "Categorical grouping attribute candidate.", "low"
    return "other", f"General {inferred_type} column.", "low"


def profile_dataframe(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute column-level statistics, inferred types, and suggested business meanings."""
    total_rows = len(df)
    results: list[dict[str, Any]] = []

    for col in df.columns:
        series = df[col]
        # Treat blank strings as missing for accurate profiling stats
        if series.dtype == "object" or pd.api.types.is_string_dtype(series):
            stripped = series.apply(lambda v: None if pd.isna(v) or str(v).strip() == "" else v)
            null_count = int(stripped.isna().sum())
            non_null_series = stripped.dropna()
        else:
            null_count = int(series.isna().sum())
            non_null_series = series.dropna()

        non_null_count = int(total_rows - null_count)
        unique_count = int(non_null_series.nunique()) if non_null_count > 0 else 0
        null_pct = round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0.0

        inferred_type = infer_column_type(series)
        semantic_role, description, confidence = suggest_semantic_role(col, inferred_type, series)

        sample_values = [str(_safe_scalar(v))[:80] for v in non_null_series.unique()[:5]]
        stats: dict[str, Any] = {
            "non_null_count": non_null_count,
            "null_count": null_count,
            "null_pct": null_pct,
            "unique_count": unique_count,
            "sample_values": sample_values,
            "role_confidence": confidence,
        }

        if inferred_type in {"integer", "float"} and non_null_count > 0:
            numeric = pd.to_numeric(non_null_series, errors="coerce").dropna()
            if not numeric.empty:
                stats["min"] = round(float(numeric.min()), 4)
                stats["max"] = round(float(numeric.max()), 4)
                stats["mean"] = round(float(numeric.mean()), 4)
                stats["median"] = round(float(numeric.median()), 4)
        elif inferred_type in {"date", "datetime"} and non_null_count > 0:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed_dates = pd.to_datetime(non_null_series, errors="coerce", format="mixed").dropna()
            if not parsed_dates.empty:
                stats["min"] = parsed_dates.min().date().isoformat()
                stats["max"] = parsed_dates.max().date().isoformat()
        elif non_null_count > 0:
            vc = non_null_series.astype(str).str.strip().value_counts().head(5)
            stats["top_values"] = [{"value": str(k)[:80], "count": int(v)} for k, v in vc.items()]

        results.append(
            {
                "column_name": str(col),
                "inferred_type": inferred_type,
                "semantic_role": semantic_role,
                "description": description,
                "profile_json": stats,
            }
        )
    return results
