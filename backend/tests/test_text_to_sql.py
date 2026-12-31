import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.v1.queries import _get_llm_override
from app.services.llm.base import LLMGenerationResult, LLMProvider

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


class StaticMockLLM(LLMProvider):
    provider_name = "mock"

    def __init__(self, payload: dict):
        self.payload = payload

    def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
        # Ensure prompt carries schema metadata only (never the entire 1000+ row dataset)
        assert "uploaded_data" in prompt
        assert "ORD-1050" not in prompt
        return LLMGenerationResult(
            raw_text=json.dumps(self.payload),
            provider="mock",
            model="mock-v1",
        )


def _upload_retail(client: TestClient, email: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "BI User"},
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


def test_end_to_end_nl_query_duckdb_and_chart(client: TestClient):
    headers, ds = _upload_retail(client, "nl2sql@example.com")
    mock = StaticMockLLM(
        {
            "sql": "SELECT category, ROUND(SUM(revenue), 2) AS total_revenue FROM uploaded_data GROUP BY category ORDER BY total_revenue DESC",
            "explanation": "Calculates total revenue per product category.",
            "clarification_needed": None,
        }
    )
    client.app.dependency_overrides[_get_llm_override] = lambda: mock
    try:
        resp = client.post(
            f"/api/v1/datasets/{ds['id']}/query",
            headers=headers,
            json={"question": "Which product category generated the highest revenue?"},
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["validation_status"] == "approved"
    assert body["execution_status"] == "success"
    assert body["row_count"] == 4
    assert body["chart"]["chart_type"] == "bar"

    # Verify history recorded
    history = client.get(f"/api/v1/datasets/{ds['id']}/queries", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 1

    # Verify saved query can be restored instantly from DuckDB with zero LLM call
    saved_id = history.json()[0]["id"]
    restored = client.get(f"/api/v1/datasets/{ds['id']}/queries/{saved_id}", headers=headers)
    assert restored.status_code == 200, restored.text
    r_body = restored.json()
    assert r_body["execution_status"] == "success"
    assert r_body["row_count"] == 4
    assert r_body["question"] == "Which product category generated the highest revenue?"
    assert len(r_body["rows"]) == 4

    # Verify role-based KPIs via DuckDB
    kpis = client.get(f"/api/v1/datasets/{ds['id']}/kpis", headers=headers)
    assert kpis.status_code == 200
    assert len(kpis.json()["kpis"]) >= 4

    # Verify Overview BI charts (trend + breakdowns) via DuckDB
    ov = client.get(f"/api/v1/datasets/{ds['id']}/overview-charts", headers=headers)
    assert ov.status_code == 200, ov.text
    ov_body = ov.json()
    assert ov_body["trend"] is not None
    assert len(ov_body["trend"]["rows"]) >= 2
    assert len(ov_body["breakdowns"]) >= 1


def test_unsafe_llm_sql_is_blocked_and_logged(client: TestClient):
    headers, ds = _upload_retail(client, "evil_llm@example.com")
    mock = StaticMockLLM(
        {
            "sql": "DELETE FROM uploaded_data",
            "explanation": "Trying something dangerous.",
            "clarification_needed": None,
        }
    )
    client.app.dependency_overrides[_get_llm_override] = lambda: mock
    try:
        resp = client.post(
            f"/api/v1/datasets/{ds['id']}/query",
            headers=headers,
            json={"question": "Delete everything"},
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert resp.status_code == 200
    body = resp.json()
    assert body["validation_status"] == "rejected"
    assert body["execution_status"] == "blocked"
    assert body["rows"] == []


def test_clarification_path_when_schema_insufficient(client: TestClient):
    headers, ds = _upload_retail(client, "clarify@example.com")
    mock = StaticMockLLM(
        {
            "sql": None,
            "explanation": "",
            "clarification_needed": "This dataset does not contain employee salaries.",
        }
    )
    client.app.dependency_overrides[_get_llm_override] = lambda: mock
    try:
        resp = client.post(
            f"/api/v1/datasets/{ds['id']}/query",
            headers=headers,
            json={"question": "What is the average employee salary?"},
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert resp.status_code == 200
    assert resp.json()["execution_status"] == "clarification_needed"
    assert "salaries" in resp.json()["clarification_needed"].lower()


def test_suggest_questions_uses_dataset_schema_with_llm_and_fallback(client: TestClient):
    headers, ds = _upload_retail(client, "suggest@example.com")

    # 1. Mock LLM returns tailored questions
    class SuggestMockLLM(LLMProvider):
        provider_name = "mock"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            assert "order_date" in prompt
            assert "ORD-1050" not in prompt
            return LLMGenerationResult(
                raw_text=json.dumps(
                    {
                        "questions": [
                            "Which category earned the highest revenue?",
                            "What is the total quantity sold per region?",
                            "Show daily revenue trends by order_date.",
                        ]
                    }
                ),
                provider="mock",
                model="mock-v1",
            )

    client.app.dependency_overrides[_get_llm_override] = lambda: SuggestMockLLM()
    try:
        r_llm = client.post(
            f"/api/v1/datasets/{ds['id']}/suggest-questions",
            headers=headers,
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert r_llm.status_code == 200
    body_llm = r_llm.json()
    assert body_llm["source"] == "llm"
    assert len(body_llm["questions"]) == 3

    # 2. When LLM fails, falls back gracefully to real dataset columns
    class BrokenLLM(LLMProvider):
        provider_name = "broken"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            raise RuntimeError("offline")

    client.app.dependency_overrides[_get_llm_override] = lambda: BrokenLLM()
    try:
        r_fb = client.post(
            f"/api/v1/datasets/{ds['id']}/suggest-questions",
            headers=headers,
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert r_fb.status_code == 200
    body_fb = r_fb.json()
    assert body_fb["source"] == "schema_fallback"
    assert len(body_fb["questions"]) >= 3


def test_multisheet_excel_list_switch_and_query_second_sheet(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "sheets@example.com", "password": "StrongPassword123!", "full_name": "Excel User"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]
    xlsx_bytes = (SAMPLE_DIR / "inventory_sample.xlsx").read_bytes()

    ds = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={
            "file": (
                "inventory_sample.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    ).json()
    assert ds["sheet_name"] == "Stock"

    # List sheets shows both Stock and Warehouses
    sheets_resp = client.get(f"/api/v1/datasets/{ds['id']}/sheets", headers=headers)
    assert sheets_resp.status_code == 200
    sheet_names = [s["name"] for s in sheets_resp.json()["sheets"]]
    assert sheet_names == ["Stock", "Warehouses"]

    # Query second sheet ('Warehouses') directly without even switching active sheet
    class WarehouseMockLLM(LLMProvider):
        provider_name = "mock"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            assert "Warehouses" in prompt
            return LLMGenerationResult(
                raw_text=json.dumps(
                    {
                        "sql": "SELECT warehouse, city, capacity_units FROM Warehouses ORDER BY capacity_units DESC",
                        "explanation": "Lists warehouses and capacities from the second sheet.",
                        "clarification_needed": None,
                    }
                ),
                provider="mock",
                model="mock-v1",
            )

    client.app.dependency_overrides[_get_llm_override] = lambda: WarehouseMockLLM()
    try:
        q_resp = client.post(
            f"/api/v1/datasets/{ds['id']}/query",
            headers=headers,
            json={"question": "Show all warehouses and their capacities"},
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert q_resp.status_code == 200, q_resp.text
    assert q_resp.json()["execution_status"] == "success"
    assert q_resp.json()["row_count"] == 3

    # Switch active sheet to 'Warehouses'
    sw = client.post(
        f"/api/v1/datasets/{ds['id']}/switch-sheet?sheet_name=Warehouses",
        headers=headers,
    )
    assert sw.status_code == 200, sw.text
    assert sw.json()["sheet_name"] == "Warehouses"
    assert sw.json()["row_count"] == 3


def test_cross_sheet_join_query_works_without_switching(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "join@example.com", "password": "StrongPassword123!", "full_name": "Join User"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]
    xlsx_bytes = (SAMPLE_DIR / "inventory_sample.xlsx").read_bytes()

    ds = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={
            "file": (
                "inventory_sample.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    ).json()

    class JoinMockLLM(LLMProvider):
        provider_name = "mock"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            assert "Stock" in prompt and "Warehouses" in prompt
            return LLMGenerationResult(
                raw_text=json.dumps(
                    {
                        "sql": (
                            "SELECT w.city, SUM(s.stock_quantity) AS total_stock "
                            "FROM Stock s JOIN Warehouses w ON s.warehouse = w.warehouse "
                            "GROUP BY w.city ORDER BY total_stock DESC"
                        ),
                        "explanation": "Joins Stock and Warehouses sheets to sum inventory by city.",
                        "clarification_needed": None,
                    }
                ),
                provider="mock",
                model="mock-v1",
            )

    client.app.dependency_overrides[_get_llm_override] = lambda: JoinMockLLM()
    try:
        resp = client.post(
            f"/api/v1/datasets/{ds['id']}/query",
            headers=headers,
            json={"question": "What is the total stock quantity in each city?"},
        )
    finally:
        client.app.dependency_overrides.pop(_get_llm_override, None)

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["execution_status"] == "success"
    assert body["row_count"] == 3
    assert set(body["columns"]) == {"city", "total_stock"}


def test_duckdb_explorer_catalog_select_and_block(client: TestClient):
    headers, ds = _upload_retail(client, "duckdb_ui@example.com")

    cat = client.get(f"/api/v1/datasets/{ds['id']}/duckdb/catalog", headers=headers)
    assert cat.status_code == 200, cat.text
    c_body = cat.json()
    assert c_body["engine"] == "DuckDB"
    assert c_body["external_access"] is False
    assert c_body["views"][0]["name"] == "uploaded_data"

    ok = client.post(
        f"/api/v1/datasets/{ds['id']}/duckdb/sql",
        headers=headers,
        json={"sql": "SELECT category, COUNT(*) AS cnt FROM uploaded_data GROUP BY category"},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["execution_status"] == "success"
    assert ok.json()["row_count"] == 4

    blocked = client.post(
        f"/api/v1/datasets/{ds['id']}/duckdb/sql",
        headers=headers,
        json={"sql": "DELETE FROM uploaded_data"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["execution_status"] == "blocked"


def test_chart_recommendation_excludes_identifier_measures():
    from app.services.visualisation import recommend_chart

    rows = [
        {"CustomerID": 17850, "revenue": 1200.5},
        {"CustomerID": 17851, "revenue": 850.0},
        {"CustomerID": 17852, "revenue": 430.25},
    ]
    chart = recommend_chart(
        ["CustomerID", "revenue"],
        rows,
        question="Show revenue by customer",
        column_roles={"CustomerID": "identifier", "revenue": "revenue"},
    )
    assert chart["chart_type"] == "bar"
    assert chart["x"] == "CustomerID"
    assert chart["y"] == ["revenue"]

    # Single-row identifier scalar must NOT become a KPI card
    kpi_check = recommend_chart(
        ["CustomerID"],
        [{"CustomerID": 17850}],
        column_roles={"CustomerID": "identifier"},
    )
    assert kpi_check["chart_type"] == "table"


def test_provider_specific_fallback_message():
    from app.services.text_to_sql import suggest_questions_for_dataset

    class OfflineGroq(LLMProvider):
        provider_name = "groq"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            raise RuntimeError("Groq API request timed out after 60s.")

    res = suggest_questions_for_dataset(
        columns=[{"column_name": "region", "inferred_type": "categorical", "semantic_role": "region"}],
        dataset_name="Sales",
        provider_name="groq",
        provider_instance=OfflineGroq(),
    )
    assert res["source"] == "schema_fallback"
    assert "groq" in res["note"].lower()
    assert "ollama" not in res["note"].lower()


def test_only_ollama_and_groq_in_provider_status():
    from app.services.llm.providers import get_provider_status

    status = get_provider_status()
    assert set(status["providers"].keys()) == {"ollama", "groq"}
