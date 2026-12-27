"""Generate small, documented synthetic sample datasets for development and testing.

Outputs in data/sample/:
1. retail_sales_sample.csv        - Clean 180-day retail transactions suitable for BI & forecasting.
2. inventory_sample.xlsx          - Non-retail inventory workbook (multi-sheet) for domain flexibility.
3. quality_test_messy.csv         - Deliberately injected quality issues for DQ evaluation.
4. quality_test_ground_truth.json - Exact ground-truth issue counts/locations for P/R/F1 testing.
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "data" / "sample"
SAMPLE_DIR.mkdir(parents=True, exist_ok=True)


def generate_retail_sales(seed: int = 42) -> None:
    rng = random.Random(seed)
    start = date(2025, 1, 1)
    products = [
        ("Espresso Blend 1kg", "Beverages", 18.50),
        ("Green Tea Box", "Beverages", 9.00),
        ("Wholegrain Oats", "Groceries", 6.20),
        ("Olive Oil 500ml", "Groceries", 14.00),
        ("Ceramic Mug", "Home", 11.50),
        ("Bamboo Cutting Board", "Home", 22.00),
        ("Dark Chocolate Bar", "Snacks", 4.50),
        ("Roasted Almonds 250g", "Snacks", 7.80),
    ]
    regions = ["Colombo", "Kandy", "Galle", "Negombo"]

    rows = []
    order_num = 1001
    for day_offset in range(180):
        current_date = start + timedelta(days=day_offset)
        # Weekend lift + gentle upward trend
        weekend_factor = 1.35 if current_date.weekday() >= 5 else 1.0
        trend_factor = 1.0 + (day_offset / 180.0) * 0.22
        num_orders = max(2, int(round(rng.gauss(5.0 * weekend_factor * trend_factor, 1.2))))

        for _ in range(num_orders):
            product, category, unit_price = rng.choice(products)
            quantity = rng.randint(1, 8)
            revenue = round(quantity * unit_price, 2)
            rows.append(
                {
                    "order_id": f"ORD-{order_num}",
                    "order_date": current_date.isoformat(),
                    "product": product,
                    "category": category,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "revenue": revenue,
                    "region": rng.choice(regions),
                    "customer_id": f"CUST-{rng.randint(100, 260)}",
                }
            )
            order_num += 1

    out_path = SAMPLE_DIR / "retail_sales_sample.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {out_path}")


def generate_inventory_json_and_csv() -> None:
    items = [
        {"sku": "SKU-001", "item_name": "Espresso Blend 1kg", "category": "Beverages", "stock_quantity": 45, "reorder_level": 20, "warehouse": "Central", "unit_cost": 11.20},
        {"sku": "SKU-002", "item_name": "Green Tea Box", "category": "Beverages", "stock_quantity": 12, "reorder_level": 25, "warehouse": "Central", "unit_cost": 4.90},
        {"sku": "SKU-003", "item_name": "Wholegrain Oats", "category": "Groceries", "stock_quantity": 80, "reorder_level": 30, "warehouse": "North", "unit_cost": 3.50},
        {"sku": "SKU-004", "item_name": "Olive Oil 500ml", "category": "Groceries", "stock_quantity": 8, "reorder_level": 15, "warehouse": "South", "unit_cost": 8.40},
        {"sku": "SKU-005", "item_name": "Ceramic Mug", "category": "Home", "stock_quantity": 64, "reorder_level": 20, "warehouse": "North", "unit_cost": 5.10},
        {"sku": "SKU-006", "item_name": "Bamboo Cutting Board", "category": "Home", "stock_quantity": 15, "reorder_level": 15, "warehouse": "Central", "unit_cost": 12.00},
        {"sku": "SKU-007", "item_name": "Dark Chocolate Bar", "category": "Snacks", "stock_quantity": 140, "reorder_level": 50, "warehouse": "South", "unit_cost": 2.10},
        {"sku": "SKU-008", "item_name": "Roasted Almonds 250g", "category": "Snacks", "stock_quantity": 5, "reorder_level": 20, "warehouse": "Central", "unit_cost": 4.30},
    ]
    json_path = SAMPLE_DIR / "inventory_sample.json"
    json_path.write_text(json.dumps(items, indent=2), encoding="utf-8")
    print(f"Wrote {len(items)} items to {json_path}")

    try:
        import pandas as pd

        xlsx_path = SAMPLE_DIR / "inventory_sample.xlsx"
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            pd.DataFrame(items).to_excel(writer, sheet_name="Stock", index=False)
            pd.DataFrame(
                [
                    {"warehouse": "Central", "city": "Colombo", "capacity_units": 500},
                    {"warehouse": "North", "city": "Kandy", "capacity_units": 300},
                    {"warehouse": "South", "city": "Galle", "capacity_units": 250},
                ]
            ).to_excel(writer, sheet_name="Warehouses", index=False)
        print(f"Wrote multi-sheet workbook to {xlsx_path}")
    except ImportError:
        print("Skipped inventory_sample.xlsx (pandas/openpyxl not installed yet).")


def generate_messy_quality_dataset() -> None:
    rows = [
        {"order_id": "T-001", "order_date": "2025-05-01", "category": "Beverages", "region": "Colombo", "quantity": "2", "revenue": "37.0"},
        {"order_id": "T-002", "order_date": "2025-05-02", "category": "Groceries", "region": "colombo ", "quantity": "3", "revenue": "18.6"},
        {"order_id": "T-003", "order_date": "03/05/2025", "category": "", "region": "Kandy", "quantity": "1", "revenue": "14.0"},
        {"order_id": "T-004", "order_date": "2025-05-04", "category": "Home", "region": "GALLE", "quantity": "-2", "revenue": "23.0"},
        {"order_id": "T-005", "order_date": "not-a-date", "category": "Snacks", "region": "Galle", "quantity": "4", "revenue": "18.0"},
        {"order_id": "T-006", "order_date": "2025-05-06", "category": "Beverages", "region": "Kandy", "quantity": "2", "revenue": "9999.0"},
        {"order_id": "T-007", "order_date": "2025-05-07", "category": "Snacks", "region": "Colombo", "quantity": "3", "revenue": "23.4"},
        {"order_id": "T-008", "order_date": "2025-05-08", "category": "Home", "region": "Colombo", "quantity": "1", "revenue": "22.0"},
        {"order_id": "T-009", "order_date": "2025-05-09", "category": "Groceries", "region": "Kandy", "quantity": "2", "revenue": "28.0"},
        {"order_id": "T-010", "order_date": "2025-05-10", "category": "Beverages", "region": "Negombo", "quantity": "5", "revenue": ""},
        {"order_id": "T-001", "order_date": "2025-05-01", "category": "Beverages", "region": "Colombo", "quantity": "2", "revenue": "37.0"},
        {"order_id": "T-011", "order_date": "2025-05-11", "category": "Snacks", "region": "Colombo", "quantity": "abc", "revenue": "15.0"},
    ]
    out_path = SAMPLE_DIR / "quality_test_messy.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    ground_truth = {
        "description": "Synthetic QA dataset with known injected issues for Precision/Recall/F1 evaluation.",
        "expected_issues": [
            {"issue_type": "missing_values", "column_name": "category", "affected_count": 1},
            {"issue_type": "missing_values", "column_name": "revenue", "affected_count": 1},
            {"issue_type": "duplicate_rows", "column_name": None, "affected_count": 1},
            {"issue_type": "inconsistent_format", "column_name": "region", "affected_count": 2},
            {"issue_type": "invalid_type", "column_name": "order_date", "affected_count": 1},
            {"issue_type": "invalid_type", "column_name": "quantity", "affected_count": 1},
            {"issue_type": "invalid_value", "column_name": "quantity", "affected_count": 1},
            {"issue_type": "potential_outlier", "column_name": "revenue", "affected_count": 1},
        ],
    }
    gt_path = SAMPLE_DIR / "quality_test_ground_truth.json"
    gt_path.write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")
    print(f"Wrote {len(rows)} rows to {out_path} and ground truth to {gt_path}")


if __name__ == "__main__":
    generate_retail_sales()
    generate_inventory_json_and_csv()
    generate_messy_quality_dataset()
