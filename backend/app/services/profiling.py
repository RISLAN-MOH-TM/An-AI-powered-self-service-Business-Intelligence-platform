import re
import warnings
from typing import Any

import pandas as pd

# Compound/token-aware semantic role rules ordered by precedence so ambiguous
# names such as StockCode, InvoiceNo, CustomerID, and StockQty classify accurately.
ROLE_RULES: list[tuple[str, list[str], str]] = [
    (
        "identifier",
        [
            "invoice_no", "invoice_num", "invoice_number", "invoice_id", "invoice",
            "stock_code", "product_code", "item_code", "sku_code", "sku",
            "customer_id", "client_id", "buyer_id", "account_id", "member_id", "user_id",
            "product_id", "item_id", "order_id", "order_no", "order_num", "order_number",
            "ticket_id", "transaction_id", "txn_id", "payment_id", "ref_no", "reference",
            "uuid", "guid", "id", "code", "no", "num", "number", "ref",
        ],
        "Unique or referencing identifier.",
    ),
    (
        "date",
        [
            "order_date", "invoice_date", "sale_date", "created_at", "updated_at",
            "transaction_date", "timestamp", "datetime", "date", "time", "day", "month", "year",
        ],
        "Date or timestamp of the record.",
    ),
    (
        "stock_quantity",
        [
            "stock_qty", "stock_quantity", "stock_level", "qty_on_hand", "on_hand",
            "inventory_qty", "inventory_count", "inventory", "reorder_level", "reorder_qty",
            "reorder", "stock",
        ],
        "Current inventory or reorder quantity.",
    ),
    (
        "quantity",
        ["qty", "quantity", "units_sold", "units", "volume", "count", "sold"],
        "Number of units sold or recorded.",
    ),
    (
        "profit",
        ["net_profit", "gross_profit", "profit", "margin", "net_income"],
        "Profit or margin monetary amount.",
    ),
    (
        "cost",
        ["unit_cost", "total_cost", "cogs", "cost", "expense"],
        "Cost or expense monetary amount.",
    ),
    (
        "unit_price",
        ["unit_price", "sale_price", "list_price", "price", "rate"],
        "Price per single unit.",
    ),
    (
        "revenue",
        ["total_revenue", "net_sales", "gross_sales", "revenue", "sales", "amount", "total", "turnover", "gmv", "income"],
        "Sales or revenue monetary amount.",
    ),
    (
        "product",
        ["product_name", "item_name", "product", "item", "goods", "article", "merchandise", "description"],
        "Product or item name/description.",
    ),
    (
        "category",
        ["category", "sub_category", "dept", "department", "segment", "type", "group", "class"],
        "Grouping category for analysis.",
    ),
    (
        "region",
        ["region", "city", "branch", "store", "country", "area", "zone", "warehouse", "location", "territory"],
        "Geographical area, branch, or warehouse.",
    ),
    (
        "customer",
        ["customer_name", "client_name", "customer", "client", "buyer", "account", "member", "user"],
        "Customer reference or segment.",
    ),
]

VALID_SEMANTIC_ROLES = {role for role, _, _ in ROLE_RULES} | {"other"}
VALID_DATA_TYPES = {"integer", "float", "boolean", "date", "datetime", "categorical", "text"}

_NUMERIC_MEASURE_ROLES = {"revenue", "unit_price", "cost", "profit", "quantity", "stock_quantity"}


def _normalise_column_name(column_name: str) -> tuple[str, list[str]]:
    """Split CamelCase / PascalCase / delimiters into snake_case and word tokens."""
    text = column_name.strip()
    # Split acronyms/CamelCase: StockCode -> Stock_Code, CustomerID -> Customer_ID
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    normalised = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    tokens = [t for t in normalised.split("_") if t]
    return normalised, tokens


def _keyword_matches(normalised: str, tokens: list[str], kw: str) -> str | None:
    """Return confidence ('high' | 'medium') if keyword matches on word boundaries, else None."""
    if normalised == kw:
        return "high"
    if "_" in kw:
        if normalised.startswith(f"{kw}_") or normalised.endswith(f"_{kw}") or f"_{kw}_" in normalised:
            return "high"
        return None
    # Single-token keyword: require exact token match so e.g. 'code' does not match 'decode'
    if kw in tokens:
        if tokens[-1] == kw:
            return "high"
        return "medium"
    return None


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
    """Return (semantic_role, description, confidence) using name tokens, type, and value stats."""
    normalised, tokens = _normalise_column_name(column_name)
    token_set = set(tokens)

    # Disambiguate StockQty / StockQuantity vs StockCode explicitly before broad rules
    has_stock_word = bool(token_set & {"stock", "inventory", "reorder", "on"})
    has_qty_word = bool(token_set & {"qty", "quantity", "level", "count", "hand"})
    has_id_word = bool(token_set & {"code", "id", "no", "num", "number", "ref", "sku", "uuid", "guid"})
    has_contact_word = bool(token_set & {"contact", "phone", "mobile", "tel", "telephone", "whatsapp", "email"})

    if has_contact_word:
        # e.g. Contact Number, Phone No, Mobile Number, Email ID are attributes, not primary identifiers
        return "other", "Contact detail (phone/mobile/email).", "high"
    if has_stock_word and has_qty_word and not has_id_word and inferred_type in {"integer", "float", "text"}:
        return "stock_quantity", "Current inventory or reorder quantity.", "high"
    if has_id_word and "date" not in token_set:
        # e.g. StockCode, InvoiceNo, CustomerID, ProductID, OrderNo
        return "identifier", "Unique or referencing identifier.", "high"

    # Strong token-boundary pattern match on column name
    for role, keywords, default_desc in ROLE_RULES:
        if role == "date" and inferred_type not in {"date", "datetime", "text", "categorical"}:
            continue
        if role in _NUMERIC_MEASURE_ROLES and inferred_type not in {"integer", "float", "text"}:
            continue
        if role == "stock_quantity" and has_id_word:
            continue
        for kw in keywords:
            confidence = _keyword_matches(normalised, tokens, kw)
            if confidence:
                return role, default_desc, confidence

    # Type- and value-based fallback suggestions
    non_null = series.dropna()
    n_non_null = len(non_null)
    if inferred_type in {"date", "datetime"}:
        return "date", "Detected date/time column.", "medium"
    if inferred_type == "integer" and n_non_null >= 10:
        n_unique = int(non_null.nunique())
        if n_unique == n_non_null:
            numeric = pd.to_numeric(non_null, errors="coerce").dropna()
            # Only suggest identifier when values look like discrete IDs (not tiny sequential measurements)
            if not numeric.empty and (float(numeric.min()) >= 100 or len(str(int(numeric.max()))) >= 4):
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
        # Treat blank strings as missing for accurate profiling stats (vectorized)
        if series.dtype == "object" or pd.api.types.is_string_dtype(series):
            missing_mask = series.isna() | (series.astype(str).str.strip() == "")
            null_count = int(missing_mask.sum())
            non_null_series = series[~missing_mask]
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
