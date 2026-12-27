import pytest

from app.services.sql_security import validate_read_only_sql

ALLOWED_COLS = ["order_id", "order_date", "product", "category", "quantity", "unit_price", "revenue", "region"]


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT category, SUM(revenue) AS total_revenue FROM uploaded_data GROUP BY category ORDER BY total_revenue DESC",
        "SELECT * FROM uploaded_data LIMIT 10",
        "WITH cat_sales AS (SELECT category, SUM(revenue) AS rev FROM uploaded_data GROUP BY category) SELECT category, rev FROM cat_sales ORDER BY rev DESC",
        "SELECT STRFTIME(order_date, '%Y-%m') AS month, SUM(revenue) AS sales FROM uploaded_data GROUP BY month ORDER BY month",
    ],
)
def test_valid_readonly_queries_pass(sql: str):
    res = validate_read_only_sql(sql, ALLOWED_COLS, max_rows=100)
    assert res.valid, f"Expected valid SQL to pass, got rejected: {res.reason}"
    assert res.safe_sql is not None
    assert "LIMIT" in res.safe_sql.upper()


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "DELETE FROM uploaded_data",
        "UPDATE uploaded_data SET revenue = 0",
        "DROP TABLE uploaded_data",
        "INSERT INTO uploaded_data VALUES (1, '2025-01-01', 'x', 'y', 1, 1.0, 1.0, 'z')",
        "ALTER TABLE uploaded_data ADD COLUMN evil TEXT",
        "CREATE TABLE pwn AS SELECT * FROM uploaded_data",
        "COPY uploaded_data TO '/tmp/leak.csv'",
        "ATTACH '/tmp/evil.db' AS evil",
        "INSTALL httpfs",
        "LOAD httpfs",
        "PRAGMA database_list",
        "SELECT * FROM uploaded_data; DROP TABLE uploaded_data",
        "SELECT * FROM other_table",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        "SELECT * FROM read_parquet('https://evil.example/data.parquet')",
        "SELECT * FROM '/etc/passwd'",
        "SELECT secret_col FROM uploaded_data",
        "SELECT * FROM duckdb_settings()",
        "SELECT getenv('SECRET_KEY') FROM uploaded_data",
    ],
)
def test_prohibited_sql_strictly_blocked(bad_sql: str):
    res = validate_read_only_sql(bad_sql, ALLOWED_COLS, max_rows=100)
    assert not res.valid, f"SECURITY FAILURE: prohibited SQL was allowed -> {bad_sql}"
    assert res.safe_sql is None


def test_limit_is_enforced_and_capped():
    res_no_limit = validate_read_only_sql("SELECT category, revenue FROM uploaded_data", ALLOWED_COLS, max_rows=50)
    assert res_no_limit.valid
    assert "LIMIT 50" in res_no_limit.safe_sql.upper()

    res_huge_limit = validate_read_only_sql("SELECT category, revenue FROM uploaded_data LIMIT 99999", ALLOWED_COLS, max_rows=50)
    assert res_huge_limit.valid
    assert "LIMIT 50" in res_huge_limit.safe_sql.upper()
