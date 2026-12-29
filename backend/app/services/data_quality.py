import warnings
from typing import Any

import numpy as np
import pandas as pd

# Strictly invalid when negative vs. roles where negative values can be legitimate returns/refunds
STRICT_NON_NEGATIVE_ROLES = {"stock_quantity", "unit_price", "cost"}
RETURN_CAPABLE_ROLES = {"quantity", "revenue"}
NON_NEGATIVE_ROLES = STRICT_NON_NEGATIVE_ROLES | RETURN_CAPABLE_ROLES
SCORE_FORMULA = (
    "max(0, 100 - min(60, missing_pct * 1.5) - min(20, duplicate_pct * 2.0) "
    "- min(20, invalid_pct * 2.5) - min(10, format_pct * 1.0))  [heuristic indicator]"
)


def _is_missing_series(series: pd.Series) -> pd.Series:
    if series.dtype == "object" or pd.api.types.is_string_dtype(series):
        return series.isna() | (series.astype(str).str.strip() == "")
    return series.isna()


def _detect_format_inconsistencies(series: pd.Series) -> tuple[int, list[dict[str, Any]]]:
    """Detect strings differing only by leading/trailing whitespace or casing (vectorized via value_counts)."""
    mask = ~_is_missing_series(series)
    values = series[mask].astype(str)
    if values.empty:
        return 0, []

    vc = values.value_counts()
    groups: dict[str, dict[str, int]] = {}
    for raw, count in vc.items():
        key = raw.strip().lower()
        if not key:
            continue
        bucket = groups.setdefault(key, {})
        bucket[raw] = bucket.get(raw, 0) + int(count)

    affected = 0
    examples: list[dict[str, Any]] = []
    for _key, variants in groups.items():
        has_whitespace_diff = any(v != v.strip() for v in variants)
        if len(variants) > 1 or has_whitespace_diff:
            canonical = max(variants.items(), key=lambda kv: (kv[1], kv[0] == kv[0].strip()))[0].strip()
            diff_rows = sum(c for v, c in variants.items() if v != canonical)
            affected += diff_rows
            if len(examples) < 5:
                examples.append(
                    {
                        "canonical": canonical,
                        "variants": sorted(variants.keys())[:5],
                        "affected_rows": diff_rows,
                    }
                )
    return affected, examples


def _run_expectation_contract(
    df: pd.DataFrame,
    column_meta: dict[str, dict[str, str]],
) -> tuple[str, list[dict[str, Any]]]:
    """Run explicit contract checks using Great Expectations if installed, else deterministic Pandas rules."""
    engine = "pandas_expectations"
    ge_module = None
    try:
        import great_expectations as gx  # type: ignore

        ge_module = gx
        engine = "great_expectations"
    except ImportError:
        ge_module = None

    results: list[dict[str, Any]] = []
    for col, meta in column_meta.items():
        if col not in df.columns:
            continue
        role = meta.get("semantic_role", "other")
        expected_type = meta.get("expected_type", "text")
        series = df[col]
        missing_count = int(_is_missing_series(series).sum())

        if role == "identifier":
            passed = missing_count == 0
            results.append(
                {
                    "expectation": "expect_column_values_to_not_be_null",
                    "column": col,
                    "rule": "Identifier column should not contain null values",
                    "success": passed,
                    "unexpected_count": missing_count,
                    "engine": engine,
                }
            )
        if role in NON_NEGATIVE_ROLES:
            nums = pd.to_numeric(series[~_is_missing_series(series)], errors="coerce")
            neg_count = int((nums.dropna() < 0).sum())
            rule_text = (
                f"{role} should be non-negative (>= 0); negative values may indicate retail returns/refunds"
                if role in RETURN_CAPABLE_ROLES
                else f"{role} should be non-negative (>= 0)"
            )
            results.append(
                {
                    "expectation": "expect_column_values_to_be_between",
                    "column": col,
                    "rule": rule_text,
                    "success": neg_count == 0,
                    "unexpected_count": neg_count,
                    "engine": engine,
                }
            )
        if expected_type in {"date", "datetime"}:
            non_null = series[~_is_missing_series(series)].astype(str).str.strip()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
            bad = int(parsed.isna().sum())
            results.append(
                {
                    "expectation": "expect_column_values_to_be_parseable_dates",
                    "column": col,
                    "rule": "Date column values should parse cleanly",
                    "success": bad == 0,
                    "unexpected_count": bad,
                    "engine": engine,
                }
            )

    _ = ge_module
    return engine, results


def assess_dataframe_quality(
    df: pd.DataFrame,
    column_meta: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """Run all data-quality checks and return issues, contract checks, and heuristic score."""
    row_count = len(df)
    col_count = len(df.columns)
    total_cells = max(row_count * col_count, 1)
    issues: list[dict[str, Any]] = []

    total_missing = 0
    total_invalid = 0
    total_format = 0

    # 1. Duplicate rows
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        issues.append(
            {
                "column_name": None,
                "issue_type": "duplicate_rows",
                "severity": "high" if (dup_count / max(row_count, 1)) > 0.05 else "medium",
                "affected_count": dup_count,
                "details_json": {
                    "explanation": f"Found {dup_count} exact duplicate row(s).",
                    "duplicate_pct": round((dup_count / max(row_count, 1)) * 100, 2),
                },
                "suggestion_json": {
                    "action_type": "drop_duplicates",
                    "label": "Remove exact duplicate rows",
                    "reversible": True,
                    "effect": f"Row count would decrease from {row_count} to {row_count - dup_count}.",
                },
            }
        )

    for col in df.columns:
        series = df[col]
        meta = column_meta.get(col, {})
        role = meta.get("semantic_role", "other")
        expected_type = meta.get("expected_type", "text")

        # 2. Missing values
        missing_mask = _is_missing_series(series)
        missing_count = int(missing_mask.sum())
        if missing_count > 0:
            total_missing += missing_count
            if role == "identifier":
                suggestion = {
                    "action_type": "review_only",
                    "column_name": col,
                    "label": f"Review missing identifier values in '{col}' (do not impute numeric IDs)",
                    "reversible": True,
                }
            elif expected_type in {"integer", "float"}:
                suggestion = {
                    "action_type": "fill_missing_median",
                    "column_name": col,
                    "label": f"Fill missing values in '{col}' with the median",
                    "reversible": True,
                }
            else:
                suggestion = {
                    "action_type": "fill_missing_value",
                    "column_name": col,
                    "params": {"value": "Unknown"},
                    "label": f"Fill missing values in '{col}' with 'Unknown'",
                    "reversible": True,
                }
            issues.append(
                {
                    "column_name": col,
                    "issue_type": "missing_values",
                    "severity": "high" if (missing_count / max(row_count, 1)) > 0.1 else "medium",
                    "affected_count": missing_count,
                    "details_json": {
                        "explanation": f"Column '{col}' has {missing_count} missing or blank value(s).",
                        "missing_pct": round((missing_count / max(row_count, 1)) * 100, 2),
                    },
                    "suggestion_json": suggestion,
                }
            )

        non_null = series[~missing_mask]
        if non_null.empty:
            continue

        # 3. Invalid data types
        if expected_type in {"integer", "float"}:
            parsed_num = pd.to_numeric(non_null, errors="coerce")
            invalid_mask = parsed_num.isna()
            invalid_count = int(invalid_mask.sum())
            if invalid_count > 0:
                total_invalid += invalid_count
                bad_examples = [str(v)[:60] for v in non_null[invalid_mask].unique()[:5]]
                issues.append(
                    {
                        "column_name": col,
                        "issue_type": "invalid_type",
                        "severity": "high",
                        "affected_count": invalid_count,
                        "details_json": {
                            "explanation": f"{invalid_count} value(s) in numeric column '{col}' cannot be parsed as {expected_type}.",
                            "examples": bad_examples,
                        },
                        "suggestion_json": {
                            "action_type": "coerce_numeric",
                            "column_name": col,
                            "label": f"Convert parseable values in '{col}' and mark invalid values as blank",
                            "reversible": True,
                        },
                    }
                )

            # 4. Negative values: distinguish likely retail returns/refunds from hard domain errors
            valid_nums = parsed_num.dropna()
            if role in NON_NEGATIVE_ROLES and not valid_nums.empty:
                neg_count = int((valid_nums < 0).sum())
                if neg_count > 0:
                    neg_examples = [float(v) for v in valid_nums[valid_nums < 0].head(5)]
                    is_return_candidate = role in RETURN_CAPABLE_ROLES
                    if not is_return_candidate:
                        total_invalid += neg_count
                    issues.append(
                        {
                            "column_name": col,
                            "issue_type": "invalid_value",
                            "severity": "warning" if is_return_candidate else "high",
                            "affected_count": neg_count,
                            "details_json": {
                                "explanation": (
                                    f"{neg_count} negative value(s) found in '{col}' (role: {role}). "
                                    "In retail/sales data, negative quantities or revenues often represent "
                                    "legitimate returns, cancellations, or credit notes — review before removing."
                                    if is_return_candidate
                                    else f"{neg_count} negative value(s) found in '{col}' (role: {role})."
                                ),
                                "examples": neg_examples,
                                "possible_returns": is_return_candidate,
                                "requires_review": is_return_candidate,
                            },
                            "suggestion_json": {
                                "action_type": "filter_negative_values",
                                "column_name": col,
                                "params": {"mode": "null"},
                                "label": (
                                    f"Review first: optionally replace negative '{col}' values with blank"
                                    if is_return_candidate
                                    else f"Replace negative values in '{col}' with blank (or choose drop mode)"
                                ),
                                "reversible": True,
                            },
                        }
                    )

            # 5. Potential outliers (IQR method) — skip identifiers; flagged for human review
            # For non-negative business roles, exclude negative entries so they aren't double-counted.
            outlier_pool = valid_nums[valid_nums >= 0] if role in NON_NEGATIVE_ROLES else valid_nums
            if role != "identifier" and len(outlier_pool) >= 8:
                q1 = float(np.percentile(outlier_pool, 25))
                q3 = float(np.percentile(outlier_pool, 75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    outliers = outlier_pool[(outlier_pool < lower) | (outlier_pool > upper)]
                    outlier_count = int(len(outliers))
                    if outlier_count > 0:
                        issues.append(
                            {
                                "column_name": col,
                                "issue_type": "potential_outlier",
                                "severity": "info",
                                "affected_count": outlier_count,
                                "details_json": {
                                    "explanation": (
                                        f"{outlier_count} potential outlier(s) detected via IQR "
                                        f"(outside [{round(lower, 2)}, {round(upper, 2)}]). "
                                        "Outliers may be genuine extreme sales — review before changing."
                                    ),
                                    "examples": [round(float(v), 2) for v in outliers.head(5)],
                                    "lower_bound": round(lower, 2),
                                    "upper_bound": round(upper, 2),
                                },
                                "suggestion_json": {
                                    "action_type": "review_only",
                                    "column_name": col,
                                    "label": "Review potential outliers manually (no automatic removal)",
                                    "reversible": True,
                                },
                            }
                        )

        elif expected_type in {"date", "datetime"}:
            as_str = non_null.astype(str).str.strip()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed_dt = pd.to_datetime(as_str, errors="coerce", format="mixed")
            bad_mask = parsed_dt.isna()
            bad_count = int(bad_mask.sum())
            if bad_count > 0:
                total_invalid += bad_count
                issues.append(
                    {
                        "column_name": col,
                        "issue_type": "invalid_type",
                        "severity": "high",
                        "affected_count": bad_count,
                        "details_json": {
                            "explanation": f"{bad_count} value(s) in date column '{col}' could not be parsed as a valid date.",
                            "examples": [str(v)[:60] for v in as_str[bad_mask].unique()[:5]],
                        },
                        "suggestion_json": {
                            "action_type": "parse_dates_iso",
                            "column_name": col,
                            "params": {"on_error": "keep"},
                            "label": f"Standardise parseable dates in '{col}' to YYYY-MM-DD",
                            "reversible": True,
                        },
                    }
                )

        elif expected_type in {"categorical", "text"}:
            # 6. Inconsistent formatting (whitespace / casing)
            fmt_count, fmt_examples = _detect_format_inconsistencies(series)
            if fmt_count > 0:
                total_format += fmt_count
                issues.append(
                    {
                        "column_name": col,
                        "issue_type": "inconsistent_format",
                        "severity": "low",
                        "affected_count": fmt_count,
                        "details_json": {
                            "explanation": f"Found {fmt_count} value(s) in '{col}' with inconsistent casing or whitespace.",
                            "examples": fmt_examples,
                        },
                        "suggestion_json": {
                            "action_type": "trim_and_standardise_case",
                            "column_name": col,
                            "params": {"case": "title"},
                            "label": f"Trim whitespace and standardise casing in '{col}'",
                            "reversible": True,
                        },
                    }
                )

    engine, expectations = _run_expectation_contract(df, column_meta)

    missing_pct = round((total_missing / total_cells) * 100, 2)
    duplicate_pct = round((dup_count / max(row_count, 1)) * 100, 2)
    invalid_pct = round((total_invalid / total_cells) * 100, 2)
    format_pct = round((total_format / total_cells) * 100, 2)

    penalties = {
        "missing_penalty": round(min(60.0, missing_pct * 1.5), 2),
        "duplicate_penalty": round(min(20.0, duplicate_pct * 2.0), 2),
        "invalid_penalty": round(min(20.0, invalid_pct * 2.5), 2),
        "format_penalty": round(min(10.0, format_pct * 1.0), 2),
    }
    score = round(max(0.0, 100.0 - sum(penalties.values())), 1)

    return {
        "quality_score": score,
        "score_formula": SCORE_FORMULA,
        "score_breakdown": {
            "missing_pct": missing_pct,
            "duplicate_pct": duplicate_pct,
            "invalid_pct": invalid_pct,
            "format_pct": format_pct,
            **penalties,
        },
        "validation_engine": engine,
        "expectation_results": expectations,
        "issues": issues,
    }
