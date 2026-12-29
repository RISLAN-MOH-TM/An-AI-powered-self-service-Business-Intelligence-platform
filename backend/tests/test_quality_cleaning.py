import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def _setup_messy_dataset(client: TestClient, email: str = "qa@example.com"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "QA User"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]

    messy_bytes = (SAMPLE_DIR / "quality_test_messy.csv").read_bytes()
    upload = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("quality_test_messy.csv", messy_bytes, "text/csv")},
    )
    assert upload.status_code == 201, upload.text
    ds = upload.json()

    # Confirm expected types and semantic roles so invalid_type/invalid_value checks fire
    confirm = client.post(
        f"/api/v1/datasets/{ds['id']}/confirm-schema",
        headers=headers,
        json={
            "columns": [
                {"column_name": "order_id", "confirmed_type": "text", "semantic_role": "identifier", "description": "Order ID"},
                {"column_name": "order_date", "confirmed_type": "date", "semantic_role": "date", "description": "Order Date"},
                {"column_name": "category", "confirmed_type": "categorical", "semantic_role": "category", "description": "Category"},
                {"column_name": "region", "confirmed_type": "categorical", "semantic_role": "region", "description": "Region"},
                {"column_name": "quantity", "confirmed_type": "integer", "semantic_role": "quantity", "description": "Quantity"},
                {"column_name": "revenue", "confirmed_type": "float", "semantic_role": "revenue", "description": "Revenue"},
            ]
        },
    )
    assert confirm.status_code == 200
    return headers, ds, hashlib.sha256(messy_bytes).hexdigest()


def test_quality_detection_precision_recall_f1(client: TestClient):
    headers, ds, _ = _setup_messy_dataset(client)
    resp = client.post(f"/api/v1/datasets/{ds['id']}/quality-check", headers=headers)
    assert resp.status_code == 200, resp.text
    report = resp.json()

    assert 0 <= report["quality_score"] < 100
    assert len(report["expectation_results"]) >= 3

    ground_truth = json.loads((SAMPLE_DIR / "quality_test_ground_truth.json").read_text(encoding="utf-8"))
    expected = {(i["issue_type"], i["column_name"]) for i in ground_truth["expected_issues"]}
    detected = {(i["issue_type"], i["column_name"]) for i in report["issues"]}

    tp = len(expected & detected)
    fp = len(detected - expected)
    fn = len(expected - detected)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    # Honest evaluation thresholds: 1.5*IQR can occasionally flag a mild natural value
    # (e.g., quantity=5 in a small skewed sample) as a potential outlier for human review.
    print(f"DQ Evaluation -> TP={tp}, FP={fp}, FN={fn}, Precision={precision:.3f}, Recall={recall:.3f}, F1={f1:.3f}")
    assert precision >= 0.85, f"Too many false positives: {detected - expected}"
    assert recall == 1.0, f"Missed expected issues: {expected - detected}"
    assert f1 >= 0.90


def test_cleaning_preview_apply_undo_preserves_original(client: TestClient):
    headers, ds, original_sha = _setup_messy_dataset(client, "clean@example.com")
    initial_rows = ds["row_count"]
    assert ds["original_sha256"] == original_sha

    # Preview removing duplicates (must not mutate row count)
    preview = client.post(
        f"/api/v1/datasets/{ds['id']}/cleaning-preview",
        headers=headers,
        json={"action_type": "drop_duplicates"},
    )
    assert preview.status_code == 200
    p_body = preview.json()
    assert p_body["affected_count"] == 1
    assert p_body["rows_after"] == initial_rows - 1

    # Apply duplicate removal -> version 2
    applied = client.post(
        f"/api/v1/datasets/{ds['id']}/cleaning-apply",
        headers=headers,
        json={"action_type": "drop_duplicates"},
    )
    assert applied.status_code == 200
    a_body = applied.json()
    assert a_body["new_version_number"] == 2
    assert a_body["row_count"] == initial_rows - 1
    action_id = a_body["action"]["id"]

    # Original file hash unchanged
    after_ds = client.get(f"/api/v1/datasets/{ds['id']}", headers=headers).json()
    assert after_ds["original_sha256"] == original_sha
    assert after_ds["row_count"] == initial_rows - 1

    # Undo restores row count back to version 1
    undo = client.post(
        f"/api/v1/datasets/{ds['id']}/cleaning-actions/{action_id}/undo",
        headers=headers,
    )
    assert undo.status_code == 200
    assert undo.json()["is_reverted"] is True

    restored = client.get(f"/api/v1/datasets/{ds['id']}", headers=headers).json()
    assert restored["row_count"] == initial_rows
    assert restored["original_sha256"] == original_sha


def test_returns_aware_quality_and_identifier_exclusion():
    import pandas as pd
    from app.services.data_quality import assess_dataframe_quality

    df = pd.DataFrame(
        {
            "CustomerID": [10001, 10002, 10003, 10004, 10005, 10006, 10007, 10008, 10009, 99999],
            "Quantity": [5, 6, 4, 3, -2, 7, 5, 4, 6, 5],
            "UnitPrice": [10.0, 12.0, -5.0, 9.5, 11.0, 10.5, 8.5, 9.0, 10.0, 11.5],
        }
    )
    meta = {
        "CustomerID": {"semantic_role": "identifier", "expected_type": "integer"},
        "Quantity": {"semantic_role": "quantity", "expected_type": "integer"},
        "UnitPrice": {"semantic_role": "unit_price", "expected_type": "float"},
    }
    report = assess_dataframe_quality(df, meta)

    # CustomerID must NOT trigger IQR outlier detection
    outlier_cols = {i["column_name"] for i in report["issues"] if i["issue_type"] == "potential_outlier"}
    assert "CustomerID" not in outlier_cols

    qty_neg = [i for i in report["issues"] if i["column_name"] == "Quantity" and i["issue_type"] == "invalid_value"]
    price_neg = [i for i in report["issues"] if i["column_name"] == "UnitPrice" and i["issue_type"] == "invalid_value"]
    assert len(qty_neg) == 1
    assert qty_neg[0]["severity"] == "warning"
    assert qty_neg[0]["details_json"]["possible_returns"] is True

    assert len(price_neg) == 1
    assert price_neg[0]["severity"] == "high"
    assert price_neg[0]["details_json"]["possible_returns"] is False
