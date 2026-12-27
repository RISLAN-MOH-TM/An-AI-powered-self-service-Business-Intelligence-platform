import io
import json
from pathlib import Path

from fastapi.testclient import TestClient

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def _auth_and_workspace(client: TestClient, email: str = "owner@example.com"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Owner"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_list = client.get("/api/v1/workspaces", headers=headers).json()
    return headers, ws_list[0]["id"]


def test_upload_csv_profile_preview_and_confirm_schema(client: TestClient):
    headers, ws_id = _auth_and_workspace(client)
    csv_bytes = (SAMPLE_DIR / "retail_sales_sample.csv").read_bytes()

    resp = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("retail_sales_sample.csv", csv_bytes, "text/csv")},
        data={"name": "Retail Demo"},
    )
    assert resp.status_code == 201, resp.text
    ds = resp.json()
    assert ds["file_type"] == "csv"
    assert ds["row_count"] > 500
    assert ds["column_count"] == 9
    assert len(ds["original_sha256"]) == 64

    col_map = {c["column_name"]: c for c in ds["columns"]}
    assert col_map["order_date"]["semantic_role"] == "date"
    assert col_map["revenue"]["semantic_role"] == "revenue"
    assert col_map["quantity"]["semantic_role"] == "quantity"
    assert col_map["region"]["semantic_role"] == "region"

    # Preview
    preview = client.get(f"/api/v1/datasets/{ds['id']}/preview?limit=10", headers=headers)
    assert preview.status_code == 200
    p_body = preview.json()
    assert len(p_body["rows"]) == 10
    assert p_body["total_rows"] == ds["row_count"]

    # Confirm schema for all columns
    confirm_payload = {
        "columns": [
            {
                "column_name": c["column_name"],
                "confirmed_type": c["inferred_type"],
                "semantic_role": c["semantic_role"],
                "description": f"Confirmed: {c['column_name']}",
            }
            for c in ds["columns"]
        ]
    }
    confirmed = client.post(
        f"/api/v1/datasets/{ds['id']}/confirm-schema",
        headers=headers,
        json=confirm_payload,
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "schema_confirmed"
    assert all(c["is_confirmed"] for c in confirmed.json()["columns"])


def test_upload_json_and_xlsx_multisheet(client: TestClient):
    headers, ws_id = _auth_and_workspace(client, "multi@example.com")

    json_bytes = (SAMPLE_DIR / "inventory_sample.json").read_bytes()
    r_json = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("inventory_sample.json", json_bytes, "application/json")},
    )
    assert r_json.status_code == 201, r_json.text
    assert r_json.json()["row_count"] == 8

    xlsx_bytes = (SAMPLE_DIR / "inventory_sample.xlsx").read_bytes()
    r_xlsx = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={
            "file": (
                "inventory_sample.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"sheet_name": "Warehouses"},
    )
    assert r_xlsx.status_code == 201, r_xlsx.text
    assert r_xlsx.json()["sheet_name"] == "Warehouses"
    assert r_xlsx.json()["row_count"] == 3


def test_invalid_uploads_rejected(client: TestClient):
    headers, ws_id = _auth_and_workspace(client, "bad@example.com")

    # Unsupported extension
    r1 = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("script.exe", b"mz", "application/octet-stream")},
    )
    assert r1.status_code == 400

    # Empty file
    r2 = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert r2.status_code == 400

    # Nested JSON
    nested = json.dumps([{"a": {"nested": 1}}]).encode("utf-8")
    r3 = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("nested.json", nested, "application/json")},
    )
    assert r3.status_code == 400


def test_dataset_ownership_isolated(client: TestClient):
    alice_headers, alice_ws = _auth_and_workspace(client, "alice2@example.com")
    bob_headers, _ = _auth_and_workspace(client, "bob2@example.com")

    csv_buf = io.BytesIO(b"a,b\n1,2\n3,4\n")
    upload = client.post(
        f"/api/v1/workspaces/{alice_ws}/datasets/upload",
        headers=alice_headers,
        files={"file": ("tiny.csv", csv_buf.getvalue(), "text/csv")},
    )
    assert upload.status_code == 201
    ds_id = upload.json()["id"]

    assert client.get(f"/api/v1/datasets/{ds_id}", headers=bob_headers).status_code == 404
    assert client.get(f"/api/v1/datasets/{ds_id}/preview", headers=bob_headers).status_code == 404
    assert client.delete(f"/api/v1/datasets/{ds_id}", headers=bob_headers).status_code == 404
