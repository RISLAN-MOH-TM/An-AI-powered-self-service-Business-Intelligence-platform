# Sample Dataset Cards

All starter datasets in `data/sample/` are **synthetic** and contain zero personal or confidential data. They are generated reproducibly by `scripts/generate_sample_datasets.py`.

## 1. `retail_sales_sample.csv`
- **Source:** Synthetic (`seed=42`)
- **Rows / Columns:** 1,085 rows × 9 columns
- **Date range:** 2025-01-01 to 2025-06-29 (180 daily periods)
- **Columns:** `order_id`, `order_date`, `product`, `category`, `quantity`, `unit_price`, `revenue`, `region`, `customer_id`
- **Purpose:** Primary BI KPI, NL-to-SQL, Plotly visualisation, and retail sales forecasting (daily/weekly) demonstration.

## 2. `inventory_sample.json` & `inventory_sample.xlsx`
- **Source:** Synthetic
- **Rows / Columns:** 8 stock items (plus multi-sheet `Warehouses` tab with 3 warehouses in `.xlsx`)
- **Purpose:** Demonstrates multi-domain flexibility (non-retail inventory analysis), flat JSON upload, and Excel worksheet selection.

## 3. `quality_test_messy.csv` & `quality_test_ground_truth.json`
- **Source:** Synthetic with deliberately injected defects
- **Rows / Columns:** 12 rows × 6 columns
- **Injected issues:** Missing category, missing revenue, 1 exact duplicate row, inconsistent region casing/whitespace, unparseable date, unparseable numeric quantity, negative quantity, extreme revenue outlier (`9999.0`).
- **Purpose:** Automated Precision, Recall, and F1-score evaluation for the data-quality engine.
