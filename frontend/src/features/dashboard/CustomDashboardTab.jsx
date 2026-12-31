import React, { useEffect, useState } from "react";
import {
  Check,
  GripVertical,
  LayoutGrid,
  Pencil,
  Plus,
  Printer,
  RefreshCw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { apiRequest } from "../../api/client.js";
import PlotlyChart, { buildQueryPlotlyData } from "../../components/PlotlyChart.jsx";

const SPAN_CLASS = {
  4: "lg:col-span-4",
  6: "lg:col-span-6",
  12: "lg:col-span-12",
};

const CHART_OPTIONS = [
  { id: "auto", label: "Auto" },
  { id: "bar", label: "Bar" },
  { id: "hbar", label: "H-Bar" },
  { id: "line", label: "Line" },
  { id: "pie", label: "Donut" },
  { id: "scatter", label: "Scatter" },
  { id: "kpi", label: "KPI" },
  { id: "table", label: "Table" },
];

function computeHeadlineMetric(result) {
  if (!result || result.execution_status !== "success") return null;
  const rows = result.rows || [];
  const cols = result.columns || [];
  if (!rows.length || !cols.length) return null;

  // Single scalar KPI result
  if (rows.length === 1 && cols.length <= 2) {
    const valCol = cols[cols.length - 1];
    const v = rows[0][valCol];
    if (typeof v === "number" && Number.isFinite(v)) {
      return {
        label: valCol,
        value: v.toLocaleString(undefined, { maximumFractionDigits: 2 }),
        isPureKpi: true,
      };
    }
  }

  // Otherwise show sum of first numeric column as compact executive metric above chart
  for (const col of cols) {
    const nums = rows
      .map((r) => (typeof r[col] === "number" && Number.isFinite(r[col]) ? r[col] : null))
      .filter((n) => n !== null);
    if (nums.length === rows.length && nums.length > 0) {
      const sum = nums.reduce((a, b) => a + b, 0);
      return {
        label: `Total ${col}`,
        value: sum.toLocaleString(undefined, { maximumFractionDigits: 2 }),
        isPureKpi: false,
      };
    }
  }
  return null;
}

export default function CustomDashboardTab({ dataset, onNavigateTab }) {
  const [widgets, setWidgets] = useState([]);
  const [resultsByQuery, setResultsByQuery] = useState({});
  const [loadingByWidget, setLoadingByWidget] = useState({});
  const [savedQueries, setSavedQueries] = useState([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshingAll, setRefreshingAll] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Inline rename state
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");

  // Native HTML5 drag-and-drop state
  const [dragId, setDragId] = useState(null);
  const [dragOverId, setDragOverId] = useState(null);

  async function fetchWidgetData(widget) {
    setLoadingByWidget((prev) => ({ ...prev, [widget.id]: true }));
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/queries/${widget.query_id}`);
      setResultsByQuery((prev) => ({ ...prev, [widget.query_id]: res }));
    } catch (err) {
      setResultsByQuery((prev) => ({
        ...prev,
        [widget.query_id]: {
          execution_status: "failed",
          error_message: err.message || "Could not load widget data.",
        },
      }));
    } finally {
      setLoadingByWidget((prev) => ({ ...prev, [widget.id]: false }));
    }
  }

  async function loadDashboard() {
    setLoading(true);
    setError("");
    try {
      const [list, hist] = await Promise.all([
        apiRequest(`/datasets/${dataset.id}/dashboard/widgets`),
        apiRequest(`/datasets/${dataset.id}/queries`).catch(() => []),
      ]);
      setWidgets(list || []);
      setSavedQueries((hist || []).filter((q) => q.execution_status === "success"));
      await Promise.all((list || []).map((w) => fetchWidgetData(w)));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, [dataset.id]);

  async function handleRefreshAll() {
    setRefreshingAll(true);
    setError("");
    try {
      await Promise.all(widgets.map((w) => fetchWidgetData(w)));
      setNotice("All pinned charts refreshed from the latest active dataset copy.");
      setTimeout(() => setNotice(""), 3000);
    } finally {
      setRefreshingAll(false);
    }
  }

  async function handlePinFromHistory(q) {
    setError("");
    try {
      const created = await apiRequest(`/datasets/${dataset.id}/dashboard/widgets`, {
        method: "POST",
        body: { query_id: q.id, title: q.question, col_span: 6 },
      });
      setWidgets((prev) => (prev.some((w) => w.id === created.id) ? prev : [...prev, created]));
      setPickerOpen(false);
      await fetchWidgetData(created);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUpdateWidget(widgetId, patch) {
    setError("");
    try {
      const updated = await apiRequest(
        `/datasets/${dataset.id}/dashboard/widgets/${widgetId}`,
        { method: "PATCH", body: patch }
      );
      setWidgets((prev) => prev.map((w) => (w.id === widgetId ? updated : w)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveTitle(widgetId) {
    const trimmed = editingTitle.trim();
    setEditingId(null);
    if (!trimmed) return;
    await handleUpdateWidget(widgetId, { title: trimmed });
  }

  async function handleDelete(widgetId) {
    setError("");
    try {
      await apiRequest(`/datasets/${dataset.id}/dashboard/widgets/${widgetId}`, {
        method: "DELETE",
      });
      setWidgets((prev) => prev.filter((w) => w.id !== widgetId));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDrop(targetId) {
    if (!dragId || dragId === targetId) {
      setDragId(null);
      setDragOverId(null);
      return;
    }
    const oldIndex = widgets.findIndex((w) => w.id === dragId);
    const newIndex = widgets.findIndex((w) => w.id === targetId);
    if (oldIndex === -1 || newIndex === -1) {
      setDragId(null);
      setDragOverId(null);
      return;
    }
    const reordered = [...widgets];
    const [moved] = reordered.splice(oldIndex, 1);
    reordered.splice(newIndex, 0, moved);
    setWidgets(reordered);
    setDragId(null);
    setDragOverId(null);

    try {
      const saved = await apiRequest(`/datasets/${dataset.id}/dashboard/widgets/reorder`, {
        method: "PUT",
        body: { widget_ids: reordered.map((w) => w.id) },
      });
      setWidgets(saved);
    } catch (err) {
      setError(err.message);
      loadDashboard();
    }
  }

  const pinnedIds = new Set(widgets.map((w) => w.query_id));
  const availableQueries = savedQueries.filter((q) => !pinnedIds.has(q.id));

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <section className="ledger-panel px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-ink inline-flex items-center gap-2">
            <LayoutGrid className="w-4 h-4 text-ledger-700" />
            Custom BI Dashboard
            <span className="text-xs font-normal text-muted tabular-nums">
              ({widgets.length} pinned)
            </span>
          </p>
          <p className="text-xs text-muted mt-0.5">
            Drag cards by their handle to rearrange. Refresh re-runs approved read-only SQL in DuckDB with zero AI calls.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <button
            type="button"
            onClick={() => setPickerOpen((o) => !o)}
            className="inline-flex items-center gap-1.5 rounded-md border border-ledger-200 bg-ledger-50 hover:bg-ledger-100 text-ledger-700 text-xs font-semibold px-3 py-2 transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            Add saved question
          </button>
          <button
            type="button"
            onClick={handleRefreshAll}
            disabled={refreshingAll || widgets.length === 0}
            className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted disabled:opacity-60 text-ink text-xs font-medium px-3 py-2 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshingAll ? "animate-spin" : ""}`} />
            {refreshingAll ? "Refreshing..." : "Refresh all"}
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            disabled={widgets.length === 0}
            className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted disabled:opacity-60 text-ink text-xs font-medium px-3 py-2 transition-colors"
          >
            <Printer className="w-3.5 h-3.5" />
            Export PDF / Print
          </button>
        </div>
      </section>

      {/* Quick Picker to Pin Saved Questions */}
      {pickerOpen && (
        <section className="ledger-panel p-4 space-y-3 border-ledger-200">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-ink">
              Select a saved question to pin ({availableQueries.length} available)
            </p>
            <button
              type="button"
              onClick={() => setPickerOpen(false)}
              className="text-muted hover:text-ink"
              aria-label="Close picker"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {availableQueries.length === 0 ? (
            <p className="text-xs text-muted">
              All successful questions are already pinned. Ask a new question in{" "}
              <button
                type="button"
                onClick={() => onNavigateTab?.("query")}
                className="text-ledger-700 font-medium hover:underline"
              >
                Ask questions
              </button>{" "}
              to add more charts.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-h-56 overflow-auto pr-1">
              {availableQueries.map((q) => (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => handlePinFromHistory(q)}
                  className="text-left rounded-md border border-line bg-paper/70 hover:border-ledger-200 hover:bg-ledger-50 px-3 py-2.5 text-xs transition-colors flex items-start justify-between gap-3"
                >
                  <span className="text-ink line-clamp-2">{q.question}</span>
                  <span className="text-[11px] font-medium text-ledger-700 shrink-0 inline-flex items-center gap-1">
                    <Plus className="w-3 h-3" />
                    Pin
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>
      )}

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-md bg-ledger-50 border border-ledger-200 px-4 py-2.5 text-xs text-ledger-800 inline-flex items-center gap-2">
          <Check className="w-3.5 h-3.5 text-ledger-600" />
          {notice}
        </div>
      )}

      {loading ? (
        <div className="ledger-panel p-10 text-center text-sm text-muted">
          Loading your dashboard cards...
        </div>
      ) : widgets.length === 0 ? (
        <section className="ledger-panel p-10 text-center space-y-4">
          <div className="w-11 h-11 rounded-xl bg-ledger-50 border border-ledger-200 text-ledger-700 flex items-center justify-center mx-auto">
            <LayoutGrid className="w-5 h-5" />
          </div>
          <div className="space-y-1 max-w-md mx-auto">
            <h3 className="text-base font-semibold text-ink">
              Build your custom BI overview
            </h3>
            <p className="text-xs text-muted leading-relaxed">
              Pin charts from your saved questions to arrange KPIs, bars, lines, donuts, and tables side by side—just like Power BI.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-2.5">
            {availableQueries.length > 0 && (
              <button
                type="button"
                onClick={() => setPickerOpen(true)}
                className="cyan-cta-btn inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold"
              >
                <Plus className="w-3.5 h-3.5" />
                Add from {availableQueries.length} saved question(s)
              </button>
            )}
            <button
              type="button"
              onClick={() => onNavigateTab?.("query")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line-strong bg-surface hover:bg-surface-muted px-4 py-2 text-xs font-medium text-ink"
            >
              <Sparkles className="w-3.5 h-3.5 text-ledger-700" />
              Go to Ask questions
            </button>
          </div>
        </section>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
          {widgets.map((widget) => {
            const res = resultsByQuery[widget.query_id];
            const isLoading = Boolean(loadingByWidget[widget.id]);
            const effectiveType =
              widget.chart_type || res?.chart?.chart_type || "table";
            const headline = computeHeadlineMetric(res);
            const plotlySpec =
              res && res.execution_status === "success" && effectiveType !== "kpi" && effectiveType !== "table"
                ? buildQueryPlotlyData(res.rows, res.chart, widget.chart_type || null, res.columns)
                : { data: [], layout: {}, note: "" };

            const isDragging = dragId === widget.id;
            const isOver = dragOverId === widget.id && dragId !== widget.id;

            return (
              <article
                key={widget.id}
                draggable
                onDragStart={(e) => {
                  setDragId(widget.id);
                  e.dataTransfer.effectAllowed = "move";
                }}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.dataTransfer.dropEffect = "move";
                  if (dragOverId !== widget.id) setDragOverId(widget.id);
                }}
                onDragLeave={() => {
                  if (dragOverId === widget.id) setDragOverId(null);
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  handleDrop(widget.id);
                }}
                onDragEnd={() => {
                  setDragId(null);
                  setDragOverId(null);
                }}
                className={`ledger-panel flex flex-col justify-between overflow-hidden transition-all ${
                  SPAN_CLASS[widget.col_span] || "lg:col-span-6"
                } ${isDragging ? "opacity-50 scale-[0.99]" : ""} ${
                  isOver ? "ring-2 ring-ledger-500 border-ledger-400" : ""
                }`}
              >
                {/* Card Header */}
                <div className="px-4 pt-3.5 pb-2 flex items-start justify-between gap-2 border-b border-line/60">
                  <div className="flex items-start gap-2 min-w-0 flex-1">
                    <span
                      title="Drag to reorder"
                      className="mt-0.5 text-muted/70 hover:text-ink cursor-grab active:cursor-grabbing shrink-0"
                    >
                      <GripVertical className="w-4 h-4" />
                    </span>

                    <div className="min-w-0 flex-1">
                      {editingId === widget.id ? (
                        <input
                          autoFocus
                          value={editingTitle}
                          onChange={(e) => setEditingTitle(e.target.value)}
                          onBlur={() => handleSaveTitle(widget.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") handleSaveTitle(widget.id);
                            if (e.key === "Escape") setEditingId(null);
                          }}
                          className="ledger-input w-full px-2 py-0.5 text-xs font-semibold"
                        />
                      ) : (
                        <h3
                          onDoubleClick={() => {
                            setEditingId(widget.id);
                            setEditingTitle(widget.title);
                          }}
                          title="Double-click to rename"
                          className="text-xs font-semibold text-ink leading-snug line-clamp-2 cursor-text"
                        >
                          {widget.title}
                        </h3>
                      )}
                      {headline && effectiveType !== "kpi" && (
                        <p className="mt-1 flex items-baseline gap-2 tabular-nums">
                          <span className="text-xl font-bold tracking-tight text-ink">
                            {headline.value}
                          </span>
                          <span className="text-[10px] text-muted truncate">
                            {headline.label}
                          </span>
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-1 shrink-0 print:hidden">
                    <button
                      type="button"
                      title="Rename card"
                      onClick={() => {
                        setEditingId(widget.id);
                        setEditingTitle(widget.title);
                      }}
                      className="p-1 rounded text-muted hover:text-ink hover:bg-surface-muted"
                    >
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Refresh card"
                      onClick={() => fetchWidgetData(widget)}
                      className="p-1 rounded text-muted hover:text-ink hover:bg-surface-muted"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
                    </button>
                    <button
                      type="button"
                      title="Unpin from dashboard"
                      onClick={() => handleDelete(widget.id)}
                      className="p-1 rounded text-muted hover:text-risk-700 hover:bg-risk-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Card Body */}
                <div className="p-4 flex-1 flex flex-col justify-center min-h-[210px]">
                  {isLoading && !res ? (
                    <p className="text-xs text-muted text-center">Running saved SQL...</p>
                  ) : !res || res.execution_status !== "success" ? (
                    <p className="text-xs text-risk-700 bg-risk-50 border border-risk-200 rounded-md p-3">
                      {res?.error_message || "Could not execute this saved query."}
                    </p>
                  ) : effectiveType === "kpi" ? (
                    <div className="py-6 text-center">
                      <p className="text-xs text-muted">
                        {headline?.label || res.columns?.[res.columns.length - 1] || "Value"}
                      </p>
                      <p className="text-4xl font-bold tracking-tight text-ink tabular-nums mt-2">
                        {headline?.value ||
                          String(res.rows?.[0]?.[res.columns?.[res.columns.length - 1]] ?? "—")}
                      </p>
                      <p className="text-[11px] text-muted mt-2 tabular-nums">
                        {res.row_count} row(s) • DuckDB live
                      </p>
                    </div>
                  ) : effectiveType === "table" || plotlySpec.data.length === 0 ? (
                    <div className="overflow-auto max-h-[240px] border border-line rounded-md">
                      <table className="min-w-full text-[11px]">
                        <thead>
                          <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                            {(res.columns || []).map((c) => (
                              <th key={c} className="px-3 py-2 text-left whitespace-nowrap">
                                {c}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line tabular-nums">
                          {(res.rows || []).slice(0, 50).map((row, idx) => (
                            <tr key={idx} className="hover:bg-paper/60">
                              {(res.columns || []).map((c) => (
                                <td key={c} className="px-3 py-1.5 whitespace-nowrap text-ink">
                                  {row[c] === null ? "—" : String(row[c])}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <PlotlyChart
                      data={plotlySpec.data}
                      layout={{
                        ...plotlySpec.layout,
                        margin: { t: 18, r: 16, b: 40, l: 48 },
                      }}
                      height={widget.col_span === 12 ? 290 : 230}
                    />
                  )}
                </div>

                {/* Card Footer Controls */}
                <div className="px-4 py-2 border-t border-line/60 bg-paper/40 flex flex-wrap items-center justify-between gap-2 text-[11px] print:hidden">
                  <div className="flex items-center gap-1.5">
                    <span className="text-muted">Chart</span>
                    <select
                      aria-label="Card chart type"
                      value={widget.chart_type || "auto"}
                      onChange={(e) =>
                        handleUpdateWidget(widget.id, {
                          chart_type: e.target.value === "auto" ? null : e.target.value,
                        })
                      }
                      className="ledger-input px-2 py-0.5 text-[11px]"
                    >
                      {CHART_OPTIONS.map((opt) => (
                        <option key={opt.id} value={opt.id}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="flex items-center gap-1">
                    <span className="text-muted mr-1">Width</span>
                    {[
                      { span: 4, label: "S" },
                      { span: 6, label: "M" },
                      { span: 12, label: "L" },
                    ].map((s) => (
                      <button
                        key={s.span}
                        type="button"
                        onClick={() =>
                          handleUpdateWidget(widget.id, { col_span: s.span })
                        }
                        className={`px-2 py-0.5 rounded border text-[10px] font-semibold transition-colors ${
                          widget.col_span === s.span
                            ? "bg-ledger-600 border-ledger-600 text-white"
                            : "bg-surface border-line text-muted hover:text-ink"
                        }`}
                      >
                        {s.label}
                      </button>
                    ))}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
