import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.v1.queries import _get_llm_override
from app.services.llm.base import LLMGenerationResult, LLMProvider

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


class StaticMockLLM(LLMProvider):
    provider_name = "mock"

    def __init__(self, sql: str, explanation: str = "Mock query"):
        self.sql = sql
        self.explanation = explanation

    def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
        return LLMGenerationResult(
            raw_text=json.dumps(
                {
                    "sql": self.sql,
                    "explanation": self.explanation,
                    "clarification_needed": None,
                }
            ),
            provider="mock",
            model="mock-v1",
        )


def _setup_user_and_dataset(client: TestClient, email: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "BI Builder"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]
    csv_bytes = (SAMPLE_DIR / "retail_sales_sample.csv").read_bytes()
    ds = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("retail_sales_sample.csv", csv_bytes, "text/csv")},
    ).json()
    return headers, ds


def test_custom_dashboard_pin_update_reorder_unpin_and_isolation(client: TestClient):
    headers, ds = _setup_user_and_dataset(client, "dash_owner@example.com")
    other_headers, _ = _setup_user_and_dataset(client, "dash_other@example.com")

    # Run two valid queries and one blocked query
    client.app.dependency_overrides[_get_llm_override] = lambda: StaticMockLLM(
        "SELECT category, ROUND(SUM(revenue), 2) AS total_rev FROM uploaded_data GROUP BY category"
    )
    q1 = client.post(
        f"/api/v1/datasets/{ds['id']}/query",
        headers=headers,
        json={"question": "Total revenue by category"},
    ).json()

    client.app.dependency_overrides[_get_llm_override] = lambda: StaticMockLLM(
        "SELECT region, SUM(quantity) AS total_qty FROM uploaded_data GROUP BY region"
    )
    q2 = client.post(
        f"/api/v1/datasets/{ds['id']}/query",
        headers=headers,
        json={"question": "Total quantity by region"},
    ).json()

    client.app.dependency_overrides[_get_llm_override] = lambda: StaticMockLLM(
        "DELETE FROM uploaded_data"
    )
    q_bad = client.post(
        f"/api/v1/datasets/{ds['id']}/query",
        headers=headers,
        json={"question": "Delete everything"},
    ).json()
    client.app.dependency_overrides.pop(_get_llm_override, None)

    # Blocked query cannot be pinned
    bad_pin = client.post(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets",
        headers=headers,
        json={"query_id": q_bad["query_id"]},
    )
    assert bad_pin.status_code == 400

    # Pin q1 and q2
    p1 = client.post(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets",
        headers=headers,
        json={"query_id": q1["query_id"], "title": "Revenue by Category", "col_span": 6},
    )
    assert p1.status_code == 201, p1.text
    w1 = p1.json()

    # Idempotent duplicate pin
    p1_dup = client.post(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets",
        headers=headers,
        json={"query_id": q1["query_id"], "title": "Ignored duplicate"},
    )
    assert p1_dup.status_code == 201
    assert p1_dup.json()["id"] == w1["id"]

    p2 = client.post(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets",
        headers=headers,
        json={"query_id": q2["query_id"], "title": "Quantity by Region", "col_span": 4},
    )
    assert p2.status_code == 201
    w2 = p2.json()

    # Other user cannot list, modify, or delete owner's widgets
    assert (
        client.get(f"/api/v1/datasets/{ds['id']}/dashboard/widgets", headers=other_headers).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/datasets/{ds['id']}/dashboard/widgets/{w1['id']}", headers=other_headers
        ).status_code
        == 404
    )

    # Edit title, chart_type, and width
    upd = client.patch(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets/{w1['id']}",
        headers=headers,
        json={"title": "Category Revenue Split", "chart_type": "pie", "col_span": 12},
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Category Revenue Split"
    assert upd.json()["chart_type"] == "pie"
    assert upd.json()["col_span"] == 12

    # Reorder so w2 appears before w1
    reord = client.put(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets/reorder",
        headers=headers,
        json={"widget_ids": [w2["id"], w1["id"]]},
    )
    assert reord.status_code == 200
    assert [w["id"] for w in reord.json()] == [w2["id"], w1["id"]]

    # Unpin w2
    unpin = client.delete(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets/{w2['id']}",
        headers=headers,
    )
    assert unpin.status_code == 204

    remaining = client.get(
        f"/api/v1/datasets/{ds['id']}/dashboard/widgets", headers=headers
    ).json()
    assert [w["id"] for w in remaining] == [w1["id"]]
