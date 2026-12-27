from dataclasses import dataclass
from typing import Iterable, Optional

import sqlglot
from sqlglot import exp

APPROVED_TABLE_NAME = "uploaded_data"

_FORBIDDEN_NODE_NAMES = (
    "Insert",
    "Update",
    "Delete",
    "Drop",
    "Create",
    "Alter",
    "AlterTable",
    "TruncateTable",
    "Copy",
    "Attach",
    "Detach",
    "Pragma",
    "Command",
    "LoadData",
    "Set",
    "SetItem",
    "Grant",
    "Revoke",
    "Use",
    "Transaction",
    "Commit",
    "Rollback",
    "Merge",
    "Describe",
    "Show",
    "Install",
    "Export",
    "Load",
    "Replace",
    "Into",
)

FORBIDDEN_NODE_TYPES = tuple(
    cls for name in _FORBIDDEN_NODE_NAMES if (cls := getattr(exp, name, None)) is not None
)

ALLOWED_ROOT_TYPES = tuple(
    cls
    for name in ("Select", "Union", "Intersect", "Except", "Subquery")
    if (cls := getattr(exp, name, None)) is not None
)

FORBIDDEN_FUNCTIONS = {
    "read_csv",
    "read_csv_auto",
    "read_parquet",
    "read_json",
    "read_json_auto",
    "read_ndjson",
    "read_ndjson_auto",
    "read_blob",
    "read_text",
    "sniff_csv",
    "parquet_scan",
    "csv_scan",
    "json_scan",
    "iceberg_scan",
    "delta_scan",
    "sqlite_scan",
    "postgres_scan",
    "mysql_scan",
    "glob",
    "http_get",
    "http_post",
    "getenv",
    "current_setting",
    "duckdb_settings",
    "duckdb_tables",
    "duckdb_views",
    "duckdb_schemas",
    "duckdb_databases",
    "duckdb_extensions",
    "duckdb_secrets",
    "duckdb_columns",
    "duckdb_functions",
    "duckdb_memory",
    "duckdb_temporary_files",
    "pragma_table_info",
    "pragma_database_list",
    "pragma_version",
    "query",
    "query_table",
    "system",
    "exec",
    "eval",
}

FORBIDDEN_SCHEMAS = {"information_schema", "pg_catalog", "system", "temp", "main"}


@dataclass
class ValidationResult:
    valid: bool
    safe_sql: Optional[str] = None
    reason: str = ""
    code: str = "ok"


def _strip_sql_fences(raw_sql: str) -> str:
    text = (raw_sql or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text.rstrip().rstrip(";").strip()


def validate_read_only_sql(
    raw_sql: str,
    allowed_columns: Iterable[str],
    approved_table: str = APPROVED_TABLE_NAME,
    max_rows: int = 500,
    allowed_tables: Optional[dict[str, Iterable[str]]] = None,
) -> ValidationResult:
    """Strictly validate LLM-generated SQL using SQLGlot AST inspection (DuckDB dialect).

    When `allowed_tables` is provided (e.g. multi-sheet Excel workbooks), queries may
    safely reference any allow-listed sheet table and its columns (plus `uploaded_data`).
    """
    cleaned = _strip_sql_fences(raw_sql)
    if not cleaned:
        return ValidationResult(False, None, "Generated SQL is empty.", "empty_sql")

    try:
        statements = sqlglot.parse(cleaned, read="duckdb")
    except Exception as exc:
        return ValidationResult(
            False, None, f"SQL syntax error: {type(exc).__name__}.", "parse_error"
        )

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return ValidationResult(
            False,
            None,
            "Only a single SQL statement is permitted.",
            "multiple_statements",
        )

    ast = statements[0]

    if not isinstance(ast, ALLOWED_ROOT_TYPES):
        return ValidationResult(
            False,
            None,
            f"Only read-only SELECT queries are allowed (got {type(ast).__name__}).",
            "disallowed_statement",
        )

    # Walk the entire AST for forbidden operations
    for node in ast.walk():
        if isinstance(node, FORBIDDEN_NODE_TYPES):
            return ValidationResult(
                False,
                None,
                f"Prohibited SQL operation detected: {type(node).__name__}.",
                "forbidden_operation",
            )
        if isinstance(node, exp.Anonymous):
            fn_name = (node.name or "").strip().lower()
            if fn_name in FORBIDDEN_FUNCTIONS:
                return ValidationResult(
                    False,
                    None,
                    f"Prohibited function '{fn_name}' is not allowed.",
                    "forbidden_function",
                )
        if isinstance(node, exp.Func):
            sql_name = (getattr(node, "sql_name", lambda: "")() or "").strip().lower()
            if sql_name in FORBIDDEN_FUNCTIONS:
                return ValidationResult(
                    False,
                    None,
                    f"Prohibited function '{sql_name}' is not allowed.",
                    "forbidden_function",
                )

    # Collect declared CTE names so legitimate CTE references pass table checks
    cte_names = {
        cte.alias_or_name.strip().lower()
        for cte in ast.find_all(exp.CTE)
        if cte.alias_or_name
    }

    approved_table_lc = approved_table.strip().lower()
    allowed_tables_lc: set[str] = {approved_table_lc}
    allowed_cols_lc: set[str] = {c.strip().lower() for c in allowed_columns}
    if allowed_tables:
        for tname, tcols in allowed_tables.items():
            allowed_tables_lc.add(tname.strip().lower())
            allowed_cols_lc.update(c.strip().lower() for c in tcols)

    # Check every table reference
    for table in ast.find_all(exp.Table):
        schema_name = (table.db or "").strip().lower()
        catalog_name = (table.catalog or "").strip().lower()
        table_name = (table.name or "").strip().lower()

        if catalog_name:
            return ValidationResult(
                False,
                None,
                "Cross-database/catalog references are not allowed.",
                "forbidden_catalog",
            )
        if schema_name:
            if schema_name in FORBIDDEN_SCHEMAS or schema_name != "":
                return ValidationResult(
                    False,
                    None,
                    f"Schema-qualified reference '{schema_name}.{table_name}' is not allowed.",
                    "forbidden_schema",
                )
        # Reject file-path literal tables (e.g. FROM 'secret.csv' or 'https://...')
        if table.this and isinstance(table.this, exp.Literal):
            return ValidationResult(
                False,
                None,
                "Direct file or URL table references are not allowed.",
                "forbidden_file_ref",
            )
        if not table_name:
            return ValidationResult(
                False,
                None,
                "Table-valued functions or unnamed tables are not allowed.",
                "forbidden_table",
            )
        if table_name not in allowed_tables_lc and table_name not in cte_names:
            allowed_list = ", ".join(sorted(allowed_tables_lc))
            return ValidationResult(
                False,
                None,
                f"Table '{table.name}' is not permitted. Allowed tables: {allowed_list}.",
                "unknown_table",
            )

    # Collect explicit SELECT aliases and table aliases
    aliases_lc: set[str] = set()
    for alias_node in ast.find_all(exp.Alias):
        if alias_node.alias:
            aliases_lc.add(alias_node.alias.strip().lower())
    table_aliases_lc = {
        t.alias.strip().lower() for t in ast.find_all(exp.Table) if t.alias
    }

    has_ctes = bool(cte_names)
    for col in ast.find_all(exp.Column):
        col_name = (col.name or "").strip().lower()
        table_qual = (col.table or "").strip().lower()

        if col_name == "*":
            continue
        if table_qual and table_qual not in (
            allowed_tables_lc | cte_names | table_aliases_lc
        ):
            return ValidationResult(
                False,
                None,
                f"Column qualifier '{col.table}' references an unapproved table.",
                "unknown_table",
            )
        if not has_ctes and col_name not in allowed_cols_lc and col_name not in aliases_lc:
            return ValidationResult(
                False,
                None,
                f"Column '{col.name}' is not in the confirmed dataset schema.",
                "unknown_column",
            )

    # Enforce row limit on outer query
    safe_ast = ast
    existing_limit = ast.args.get("limit")
    if existing_limit is None:
        safe_ast = ast.limit(max_rows)
    else:
        try:
            limit_expr = existing_limit.expression
            if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
                if int(limit_expr.this) > max_rows:
                    safe_ast = ast.limit(max_rows)
            else:
                safe_ast = ast.limit(max_rows)
        except Exception:
            safe_ast = ast.limit(max_rows)

    try:
        rendered = safe_ast.sql(dialect="duckdb")
    except Exception:
        return ValidationResult(False, None, "Could not render validated SQL.", "render_error")

    return ValidationResult(True, rendered, "SQL passed security validation.", "ok")
