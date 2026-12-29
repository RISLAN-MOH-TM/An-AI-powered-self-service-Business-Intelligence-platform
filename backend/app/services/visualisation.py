from typing import Any


def _is_numeric_values(values: list[Any]) -> bool:
    non_null = [v for v in values if v is not None]
    if not non_null:
        return False
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in non_null)


def _is_date_like_values(col_name: str, values: list[Any]) -> bool:
    name_lc = col_name.lower()
    if any(k in name_lc for k in ("date", "month", "year", "day", "week", "period", "time")):
        return True
    non_null = [str(v) for v in values if v is not None][:10]
    if not non_null:
        return False
    import re

    pattern = re.compile(r"^\d{4}-\d{2}(-\d{2})?")
    return sum(1 for v in non_null if pattern.match(v)) >= max(1, len(non_null) * 0.7)


def _is_identifier_column(col_name: str, column_roles: dict[str, str] | None = None) -> bool:
    if column_roles and column_roles.get(col_name) == "identifier":
        return True
    name_lc = col_name.strip().lower()
    return name_lc in {"id", "invoice", "invoiceno", "stockcode", "customerid", "order_id", "orderid", "product_id", "productid"} or name_lc.endswith(("_id", "_no", "_code"))


def recommend_chart(
    columns: list[str],
    rows: list[dict[str, Any]],
    question: str = "",
    column_roles: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Recommend a suitable Plotly visualisation based on query result shape and column roles."""
    if not columns or not rows:
        return {"chart_type": "table", "reason": "No rows returned to chart."}

    if len(rows) == 1 and len(columns) <= 2:
        first_val = rows[0].get(columns[-1])
        if (
            isinstance(first_val, (int, float))
            and not isinstance(first_val, bool)
            and not _is_identifier_column(columns[-1], column_roles)
        ):
            return {
                "chart_type": "kpi",
                "x": columns[0] if len(columns) == 2 else None,
                "y": [columns[-1]],
                "title": columns[-1],
                "reason": "Single scalar metric is best displayed as a KPI card.",
            }

    all_numeric_cols = [c for c in columns if _is_numeric_values([r.get(c) for r in rows])]
    # Never plot identifier columns as numerical Y-axis measures
    numeric_cols = [c for c in all_numeric_cols if not _is_identifier_column(c, column_roles)]
    dimension_cols = [c for c in columns if c not in numeric_cols]
    date_cols = [c for c in dimension_cols if _is_date_like_values(c, [r.get(c) for r in rows])]

    q_lc = question.lower()

    if date_cols and numeric_cols:
        y_cols = numeric_cols[:3]
        return {
            "chart_type": "line",
            "x": date_cols[0],
            "y": y_cols,
            "title": f"{', '.join(y_cols)} over {date_cols[0]}",
            "x_label": date_cols[0],
            "y_label": y_cols[0],
            "reason": "Line chart highlights trends over time.",
        }

    if len(numeric_cols) >= 2 and not dimension_cols:
        return {
            "chart_type": "scatter",
            "x": numeric_cols[0],
            "y": [numeric_cols[1]],
            "title": f"{numeric_cols[1]} vs {numeric_cols[0]}",
            "x_label": numeric_cols[0],
            "y_label": numeric_cols[1],
            "reason": "Scatter plot reveals relationships between two numeric variables.",
        }

    if dimension_cols and numeric_cols:
        cat_col = dimension_cols[0]
        val_col = numeric_cols[0]
        vals = [r.get(val_col) for r in rows if isinstance(r.get(val_col), (int, float))]
        wants_share = any(w in q_lc for w in ("share", "proportion", "percentage", "breakdown", "split"))
        if wants_share and 2 <= len(rows) <= 6 and vals and all(v >= 0 for v in vals):
            return {
                "chart_type": "pie",
                "x": cat_col,
                "y": [val_col],
                "title": f"{val_col} share by {cat_col}",
                "reason": "Donut/pie chart summarises a small number of positive proportions.",
            }
        if len(rows) <= 30:
            y_cols = numeric_cols[:2]
            return {
                "chart_type": "bar",
                "x": cat_col,
                "y": y_cols,
                "title": f"{', '.join(y_cols)} by {cat_col}",
                "x_label": cat_col,
                "y_label": val_col,
                "reason": "Bar chart cleanly compares categories or top-N items.",
            }

    return {
        "chart_type": "table",
        "reason": "Detailed multi-column result is clearest in a sortable table.",
    }
