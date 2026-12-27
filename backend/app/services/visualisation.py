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


def recommend_chart(
    columns: list[str],
    rows: list[dict[str, Any]],
    question: str = "",
) -> dict[str, Any]:
    """Recommend a suitable Plotly visualisation based on query result shape."""
    if not columns or not rows:
        return {"chart_type": "table", "reason": "No rows returned to chart."}

    if len(rows) == 1 and len(columns) <= 2:
        first_val = rows[0].get(columns[-1])
        if isinstance(first_val, (int, float)) and not isinstance(first_val, bool):
            return {
                "chart_type": "kpi",
                "x": columns[0] if len(columns) == 2 else None,
                "y": [columns[-1]],
                "reason": "Single scalar metric is best displayed as a KPI card.",
            }

    numeric_cols = [c for c in columns if _is_numeric_values([r.get(c) for r in rows])]
    non_numeric_cols = [c for c in columns if c not in numeric_cols]
    date_cols = [c for c in non_numeric_cols if _is_date_like_values(c, [r.get(c) for r in rows])]

    q_lc = question.lower()

    if date_cols and numeric_cols:
        return {
            "chart_type": "line",
            "x": date_cols[0],
            "y": numeric_cols[:3],
            "reason": "Line chart highlights trends over time.",
        }

    if len(numeric_cols) >= 2 and not non_numeric_cols:
        return {
            "chart_type": "scatter",
            "x": numeric_cols[0],
            "y": [numeric_cols[1]],
            "reason": "Scatter plot reveals relationships between two numeric variables.",
        }

    if non_numeric_cols and numeric_cols:
        cat_col = non_numeric_cols[0]
        val_col = numeric_cols[0]
        vals = [r.get(val_col) for r in rows if isinstance(r.get(val_col), (int, float))]
        wants_share = any(w in q_lc for w in ("share", "proportion", "percentage", "breakdown", "split"))
        if wants_share and 2 <= len(rows) <= 6 and vals and all(v >= 0 for v in vals):
            return {
                "chart_type": "pie",
                "x": cat_col,
                "y": [val_col],
                "reason": "Donut/pie chart summarises a small number of positive proportions.",
            }
        if len(rows) <= 30:
            return {
                "chart_type": "bar",
                "x": cat_col,
                "y": numeric_cols[:2],
                "reason": "Bar chart cleanly compares categories or top-N items.",
            }

    return {
        "chart_type": "table",
        "reason": "Detailed multi-column result is clearest in a sortable table.",
    }
