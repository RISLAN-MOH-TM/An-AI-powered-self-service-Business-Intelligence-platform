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


@pytest.mark.parametrize(
    "bad_cte_sql",
    [
        "WITH c AS (SELECT fake_col FROM uploaded_data) SELECT fake_col FROM c",
        "WITH c AS (SELECT region, SUM(revenue) AS total_rev FROM uploaded_data GROUP BY region) SELECT c.non_existent FROM c",
        "WITH c1 AS (SELECT category, revenue FROM uploaded_data), c2 AS (SELECT category, bogus_metric FROM c1) SELECT * FROM c2",
        "WITH c AS (SELECT u.secret_column FROM uploaded_data u) SELECT * FROM c",
    ],
)
def test_cte_invalid_columns_strictly_blocked(bad_cte_sql: str):
    res = validate_read_only_sql(bad_cte_sql, ALLOWED_COLS, max_rows=100)
    assert not res.valid, f"SECURITY FAILURE: invalid CTE column was allowed -> {bad_cte_sql}"
    assert res.code == "unknown_column"


@pytest.mark.parametrize(
    "valid_cte_sql",
    [
        "WITH c1 AS (SELECT region, revenue FROM uploaded_data), c2 AS (SELECT region, SUM(revenue) AS total_rev FROM c1 GROUP BY region) SELECT x.region, x.total_rev FROM c2 x ORDER BY x.total_rev DESC",
        "WITH c AS (SELECT * FROM uploaded_data) SELECT category, SUM(revenue) AS rev FROM c GROUP BY category",
        "SELECT u.region, SUM(u.revenue) AS rev FROM uploaded_data u GROUP BY u.region",
    ],
)
def test_valid_nested_cte_and_aliases_pass(valid_cte_sql: str):
    res = validate_read_only_sql(valid_cte_sql, ALLOWED_COLS, max_rows=100)
    assert res.valid, f"Expected valid CTE SQL to pass, got rejected: {res.reason}"
