import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  LayoutDashboard,
  LayoutGrid,
  ShieldCheck,
  Sparkles,
  Table2,
  TrendingUp,
} from "lucide-react";
import { apiRequest } from "../api/client.js";
import DashboardOverviewTab from "../features/dashboard/DashboardOverviewTab.jsx";
import CustomDashboardTab from "../features/dashboard/CustomDashboardTab.jsx";
import SchemaProfileTab from "../features/datasets/SchemaProfileTab.jsx";
import QualityCleaningTab from "../features/data-quality/QualityCleaningTab.jsx";
import AiQueryTab from "../features/ai-query/AiQueryTab.jsx";
import ForecastingTab from "../features/forecasting/ForecastingTab.jsx";

const STUDIO_NAV = [
  {
    id: "dashboard",
    label: "Overview",
    hint: "KPIs & live charts",
    icon: LayoutDashboard,
  },
  {
    id: "schema",
    label: "Profile & schema",
    hint: "Types, roles & DuckDB",
    icon: Table2,
  },
  {
    id: "quality",
    label: "Quality & cleaning",
    hint: "Checks & safe fixes",
    icon: ShieldCheck,
  },
  {
    id: "query",
    label: "Ask questions",
    hint: "AI natural-language SQL",
    icon: Sparkles,
  },
  {
    id: "custom_dashboard",
    label: "My dashboard",
    hint: "Pinned charts & layout",
    icon: LayoutGrid,
  },
  {
    id: "forecast",
    label: "Forecast & explain",
    hint: "ML, SHAP & AI chat",
    icon: TrendingUp,
  },
];

export default function DatasetDetailPage() {
  const { datasetId } = useParams();
  const [dataset, setDataset] = useState(null);
  const [tab, setTab] = useState("dashboard");
  const [sheets, setSheets] = useState([]);
  const [switchingSheet, setSwitchingSheet] = useState(false);
  const [navCollapsed, setNavCollapsed] = useState(false);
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
    return <p className="text-sm text-muted">Loading BI studio...</p>;
  }

  const activeNav = STUDIO_NAV.find((n) => n.id === tab) || STUDIO_NAV[0];

  return (
    <div className="space-y-5">
      {/* Executive Full-Width Header Card (Power BI / Qlik style) */}
      <header className="ledger-panel relative overflow-hidden px-5 py-4 lg:px-6 lg:py-5">
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-[3px]"
          style={{ background: "var(--hero-grad)" }}
        />
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5 min-w-0">
            <Link
              to={`/workspaces/${dataset.workspace_id}`}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-ledger-700 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Back to workspace
            </Link>
            <div className="flex flex-wrap items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-ledger-50 border border-ledger-200 text-ledger-700 flex items-center justify-center shrink-0">
                <BarChart3 className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <h1 className="font-display text-xl lg:text-2xl font-bold tracking-tight text-ink truncate">
                  {dataset.name}
                </h1>
                <p className="text-xs text-muted flex flex-wrap items-center gap-x-3 gap-y-0.5 tabular-nums">
                  <span className="inline-flex items-center gap-1 truncate max-w-[260px]">
                    <FileSpreadsheet className="w-3.5 h-3.5 shrink-0" />
                    {dataset.original_filename}
                  </span>
                  <span>{dataset.row_count.toLocaleString()} rows</span>
                  <span>{dataset.column_count} columns</span>
                  <span>Version {dataset.versions?.length || 1}</span>
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            {sheets.length > 1 && (
              <label className="inline-flex items-center gap-2 rounded-lg border border-line bg-paper/70 px-3 py-1.5 text-xs text-muted">
                <span>Active sheet</span>
                <select
                  value={dataset.sheet_name || sheets[0].name}
                  disabled={switchingSheet}
                  onChange={(e) => handleSheetChange(e.target.value)}
                  className="bg-transparent font-semibold text-ink focus:outline-none cursor-pointer"
                >
                  {sheets.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.name} ({s.row_count})
                    </option>
                  ))}
                </select>
              </label>
            )}
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-shield-200 bg-shield-50 px-3 py-1.5 text-xs font-medium text-shield-400">
              <span className="w-1.5 h-1.5 rounded-full bg-shield-500" />
              SHA-256 <span className="font-mono">{dataset.original_sha256.slice(0, 8)}</span>
            </span>
          </div>
        </div>
      </header>

      {/* Two-Column Executive Studio Shell (Collapsible Vertical Rail + Full-Width Canvas) */}
      <div
        className={`grid grid-cols-1 gap-5 items-start transition-all duration-200 ${
          navCollapsed ? "xl:grid-cols-[58px_1fr]" : "xl:grid-cols-[214px_1fr]"
        }`}
      >
        {/* Vertical Section Rail with hide/restore arrow */}
        <nav
          aria-label="BI Studio sections"
          className="ledger-panel relative p-2 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-1 gap-1 xl:sticky xl:top-5"
        >
          <button
            type="button"
            onClick={() => setNavCollapsed((c) => !c)}
            title={navCollapsed ? "Show section labels" : "Hide section labels"}
            aria-label={navCollapsed ? "Show section labels" : "Hide section labels"}
            className="hidden xl:flex absolute -right-3 top-3 w-6 h-6 rounded-full border border-line-strong bg-surface text-muted hover:text-ledger-700 hover:border-ledger-200 items-center justify-center shadow-sm transition-colors z-10"
          >
            {navCollapsed ? (
              <ChevronRight className="w-3.5 h-3.5" />
            ) : (
              <ChevronLeft className="w-3.5 h-3.5" />
            )}
          </button>

          {STUDIO_NAV.map(({ id, label, hint, icon: Icon }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                title={navCollapsed ? `${label} — ${hint}` : label}
                onClick={() => setTab(id)}
                className={`relative w-full rounded-lg flex items-center transition-all border ${
                  navCollapsed
                    ? "justify-center p-2.5"
                    : "text-left px-3 py-2.5 items-start gap-2.5"
                } ${
                  active
                    ? "bg-ledger-50 border-ledger-200 text-ink shadow-sm"
                    : "border-transparent text-muted hover:bg-surface-muted/70 hover:text-ink"
                }`}
              >
                {active && !navCollapsed && (
                  <span className="hidden xl:block absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-ledger-700" />
                )}
                <Icon
                  className={`w-4 h-4 shrink-0 ${navCollapsed ? "" : "mt-0.5"} ${
                    active ? "text-ledger-700" : "text-muted"
                  }`}
                />
                {!navCollapsed && (
                  <div className="min-w-0">
                    <p
                      className={`text-xs font-semibold leading-tight truncate ${
                        active ? "text-ink" : "text-ink/90"
                      }`}
                    >
                      {label}
                    </p>
                    <p className="text-[10px] text-muted mt-0.5 truncate hidden sm:block">
                      {hint}
                    </p>
                  </div>
                )}
              </button>
            );
          })}
        </nav>

        {/* Active Canvas */}
        <div className="min-w-0 space-y-5">
          {/* Compact section title ribbon */}
          <div className="flex items-center justify-between gap-3 border-b border-line pb-2.5">
            <div className="flex items-center gap-2">
              <activeNav.icon className="w-4 h-4 text-ledger-700" />
              <h2 className="font-display text-base font-semibold text-ink">
                {activeNav.label}
              </h2>
              <span className="text-xs text-muted hidden sm:inline">
                — {activeNav.hint}
              </span>
            </div>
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
          {tab === "query" && (
            <AiQueryTab dataset={dataset} onNavigateTab={setTab} />
          )}
          {tab === "custom_dashboard" && (
            <CustomDashboardTab dataset={dataset} onNavigateTab={setTab} />
          )}
          {tab === "forecast" && <ForecastingTab dataset={dataset} />}
        </div>
      </div>
    </div>
  );
}
