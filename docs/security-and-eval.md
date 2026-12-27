# Recorded Baseline Verification Results

Generated from automated test suite (`python -m pytest -v -s` in `backend/`):

## 1. Data-Quality Detection (`quality_test_messy.csv`)
- **True Positives (TP):** 8
- **False Positives (FP):** 1 (`potential_outlier` on `quantity=5` under Tukey `1.5 × IQR` rule)
- **False Negatives (FN):** 0
- **Precision:** `0.889`
- **Recall:** `1.000`
- **F1-Score:** `0.941`

## 2. SQL Security Validation (`test_sql_security.py`)
- **Valid read-only queries allowed:** 4 / 4 (aggregations, `LIMIT`, CTEs, `STRFTIME`)
- **Prohibited SQL vectors blocked:** 22 / 22 (`DELETE`, `UPDATE`, `DROP`, `INSERT`, `ALTER`, `CREATE`, `COPY`, `ATTACH`, `INSTALL`, `LOAD`, `PRAGMA`, stacked queries, unknown tables, `information_schema`, `pg_catalog`, `read_csv_auto`, `read_parquet` URL, file literal table, unknown column, `duckdb_settings`, `getenv`, empty query)
- **Automatic `LIMIT` cap:** Verified

## 3. Retail Sales Forecasting (`retail_sales_sample.csv`, Daily, 20% Chronological Holdout)
- **No future data leakage test:** Passed
- **Naïve Persistence Baseline (`lag_1`):** MAE = `133.6486`, RMSE = `159.6964`
- **Random Forest Regressor (200 trees):** MAE = `101.4507`, RMSE = `123.3485`
- **Comparison:** Random Forest outperformed the naïve persistence baseline by **22.8%** on RMSE.
- **SHAP `TreeExplainer`:** Verified global feature importance and single-period contribution output with causation disclaimer.
