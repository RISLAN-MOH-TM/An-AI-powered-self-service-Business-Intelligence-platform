import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { apiRequest } from "../api/client.js";
import DashboardOverviewTab from "../features/dashboard/DashboardOverviewTab.jsx";
import SchemaProfileTab from "../features/datasets/SchemaProfileTab.jsx";
import QualityCleaningTab from "../features/data-quality/QualityCleaningTab.jsx";
import AiQueryTab from "../features/ai-query/AiQueryTab.jsx";
import ForecastingTab from "../features/forecasting/ForecastingTab.jsx";

const TABS = [
  { id: "dashboard", label: "Overview" },
  { id: "schema", label: "1. Profile & schema" },
  { id: "quality", label: "2. Quality & cleaning" },
  { id: "query", label: "3. Ask questions" },
  { id: "forecast", label: "4. Forecast & explain" },
];

export default function DatasetDetailPage() {
  const { datasetId } = useParams();
  const [dataset, setDataset] = useState(null);
  const [tab, setTab] = useState("dashboard");
  const [sheets, setSheets] = useState([]);
  const [switchingSheet, setSwitchingSheet] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest(`/datasets/${datasetId}`)
      .then((ds) => {
        setDataset(ds);
        if (ds.file_type === "xlsx") {
          apiRequest(`/datasets/${datasetId}/sheets`)
            .then((info) => setSheets(info.sheets || []))
            .catch(() => setSheets([]));
        } else {
          setSheets([]);
        }
      })
      .catch((err) => setError(err.message));
  }, [datasetId]);

  async function handleSheetChange(sheetName) {
    if (!sheetName || sheetName === dataset?.sheet_name) return;
    setSwitchingSheet(true);
    setError("");
    try {
      const updated = await apiRequest(
        `/datasets/${datasetId}/switch-sheet?sheet_name=${encodeURIComponent(sheetName)}`,
        { method: "POST" }
      );
      setDataset(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setSwitchingSheet(false);
    }
  }

  if (error) {
    return (
      <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
        {error}
      </div>
    );
  }
  if (!dataset) {
    return <p className="text-sm text-muted">Loading dataset...</p>;
  }

  return (
    <div className="space-y-7">
      <div className="space-y-2">
        <Link
          to={`/workspaces/${dataset.workspace_id}`}
          className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ledger-700"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          Back to workspace
        </Link>
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
          <div>
            <h1 className="text-[28px] font-bold tracking-tight text-ink">
              {dataset.name}
            </h1>
            <p className="text-sm text-muted mt-0.5 tabular-nums">
              {dataset.original_filename}, {dataset.row_count.toLocaleString()} rows,{" "}
              {dataset.column_count} columns, version {dataset.versions?.length || 1}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {sheets.length > 1 && (
              <label className="inline-flex items-center gap-2 text-xs text-muted">
                <span>Sheet</span>
                <select
                  value={dataset.sheet_name || sheets[0].name}
                  disabled={switchingSheet}
                  onChange={(e) => handleSheetChange(e.target.value)}
                  className="ledger-input px-2.5 py-1.5 text-xs font-medium text-ink"
                >
                  {sheets.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.name} ({s.row_count} rows)
                    </option>
                  ))}
                </select>
              </label>
            )}
            <p className="text-xs text-muted">
              Original fingerprint{" "}
              <span className="font-mono text-ink/80">
                {dataset.original_sha256.slice(0, 12)}
              </span>
            </p>
          </div>
        </div>
      </div>

      <div
        role="tablist"
        aria-label="Dataset workflow"
        className="flex gap-1 overflow-x-auto border-b border-line"
      >
        {TABS.map(({ id, label }) => {
          const active = tab === id;
          return (
            <button
              key={id}
              role="tab"
              aria-selected={active}
              onClick={() => setTab(id)}
              className={`px-3.5 py-2.5 text-sm whitespace-nowrap border-b-2 -mb-px transition-colors ${
                active
                  ? "border-ledger-600 text-ledger-700 font-semibold"
                  : "border-transparent text-muted hover:text-ink font-medium"
              }`}
            >
              {label}
            </button>
          );
        })}
      </div>

      {tab === "dashboard" && (
        <DashboardOverviewTab dataset={dataset} onNavigateTab={setTab} />
      )}
      {tab === "schema" && (
        <SchemaProfileTab dataset={dataset} onDatasetUpdated={setDataset} />
      )}
      {tab === "quality" && (
        <QualityCleaningTab dataset={dataset} onDatasetUpdated={setDataset} />
      )}
      {tab === "query" && <AiQueryTab dataset={dataset} />}
      {tab === "forecast" && <ForecastingTab dataset={dataset} />}
    </div>
  );
}
