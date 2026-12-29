import React, { useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Download,
  History,
  Pin,
  RefreshCw,
  ShieldCheck,
  ShieldX,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "../../api/client.js";
import PlotlyChart, { buildQueryPlotlyData } from "../../components/PlotlyChart.jsx";

function exportRowsToCsv(columns, rows, filename = "query_results.csv") {
  if (!columns?.length || !rows?.length) return;
  const escape = (val) => {
    const s = val === null || val === undefined ? "" : String(val);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [
    columns.map(escape).join(","),
    ...rows.map((r) => columns.map((c) => escape(r[c])).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function computeResultStats(rows, columns) {
  if (!rows?.length || !columns?.length) return null;
  for (const col of columns) {
    const nums = rows
      .map((r) => {
        const v = r[col];
        if (typeof v === "number" && Number.isFinite(v)) return v;
        if (typeof v === "string" && v.trim() !== "") {
          const n = Number(v.replace(/,/g, ""));
          if (Number.isFinite(n)) return n;
        }
        return null;
      })
      .filter((n) => n !== null);
    if (nums.length > 0 && nums.length === rows.filter((r) => r[col] !== null && r[col] !== "").length) {
      const sum = nums.reduce((a, b) => a + b, 0);
      const avg = sum / nums.length;
      const max = Math.max(...nums);
      return { column: col, sum, avg, max };
    }
  }
  return null;
}

export default function AiQueryTab({ dataset, onNavigateTab }) {
  const [question, setQuestion] = useState("");
  const [provider, setProvider] = useState("");
  const [llmStatus, setLlmStatus] = useState(null);
  const [running, setRunning] = useState(false);
  const [restoringId, setRestoringId] = useState(null);
  const [result, setResult] = useState(null);
  const [chartOverride, setChartOverride] = useState(null);
  const [showSql, setShowSql] = useState(true);
  const [history, setHistory] = useState([]);
  const [sheets, setSheets] = useState([]);
  const [error, setError] = useState("");

  const [suggestions, setSuggestions] = useState([]);
  const [suggestMeta, setSuggestMeta] = useState({ source: "", note: "" });
  const [suggestLoading, setSuggestLoading] = useState(false);
  const [pinnedQueryIds, setPinnedQueryIds] = useState([]);
  const [pinningId, setPinningId] = useState(null);

  async function loadPinnedIds() {
    try {
      const widgets = await apiRequest(`/datasets/${dataset.id}/dashboard/widgets`);
      setPinnedQueryIds((widgets || []).map((w) => w.query_id));
    } catch {
      setPinnedQueryIds([]);
    }
  }

  async function handlePinToDashboard(res) {
    if (!res?.query_id || pinningId) return;
    setPinningId(res.query_id);
    setError("");
    try {
      await apiRequest(`/datasets/${dataset.id}/dashboard/widgets`, {
        method: "POST",
        body: {
          query_id: res.query_id,
          title: res.question || "Pinned chart",
          chart_type: chartOverride || null,
          col_span: 6,
        },
      });
      setPinnedQueryIds((prev) =>
        prev.includes(res.query_id) ? prev : [...prev, res.query_id]
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setPinningId(null);
    }
  }

  async function loadSuggestions(selectedProvider = "") {
    setSuggestLoading(true);
    try {
      const qs = selectedProvider ? `?provider=${encodeURIComponent(selectedProvider)}` : "";
      const data = await apiRequest(`/datasets/${dataset.id}/suggest-questions${qs}`, {
        method: "POST",
      });
      setSuggestions(data.questions || []);
      setSuggestMeta({
        source: data.source || "",
        note: data.note || "",
        provider: data.provider || "",
      });
    } catch {
      setSuggestions([]);
      setSuggestMeta({ source: "", note: "Could not load question ideas." });
    } finally {
      setSuggestLoading(false);
    }
  }

  async function restoreSavedQuery(queryId, fallbackQuestion = "") {
    setRestoringId(queryId);
    setError("");
    setChartOverride(null);
    if (fallbackQuestion) setQuestion(fallbackQuestion);
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/queries/${queryId}`);
      setResult(res);
      setQuestion(res.question || fallbackQuestion);
    } catch (err) {
      setError(err.message);
    } finally {
      setRestoringId(null);
    }
  }

  async function loadSideData() {
    try {
      const [status, hist, sheetInfo] = await Promise.all([
        apiRequest("/llm/status"),
        apiRequest(`/datasets/${dataset.id}/queries`),
        dataset.file_type === "xlsx"
          ? apiRequest(`/datasets/${dataset.id}/sheets`).catch(() => ({ sheets: [] }))
          : Promise.resolve({ sheets: [] }),
      ]);
      setLlmStatus(status);
      const activeProv = status.active_provider || "ollama";
      setProvider((prev) => prev || activeProv);
      setHistory(hist);
      setSheets(sheetInfo.sheets || []);
      return { activeProv, hist };
    } catch {
      return { activeProv: "", hist: [] };
    }
  }

  useEffect(() => {
    let active = true;
    setResult(null);
    setChartOverride(null);
    loadPinnedIds();
    loadSideData().then(({ activeProv, hist }) => {
      if (!active) return;
      loadSuggestions(activeProv);
      // Automatically reopen the most recent saved successful answer so the view isn't blank
      const latestSuccess = (hist || []).find((h) => h.execution_status === "success");
      if (latestSuccess) {
        restoreSavedQuery(latestSuccess.id, latestSuccess.question);
      }
    });
    return () => {
      active = false;
    };
  }, [dataset.id]);

  async function handleAsk(e) {
    e?.preventDefault();
    if (!question.trim()) return;
    setRunning(true);
    setError("");
    setChartOverride(null);
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/query`, {
        method: "POST",
        body: {
          question: question.trim(),
          provider: provider || undefined,
        },
      });
      setResult(res);
      await loadSideData();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  const plotlySpec =
    result && result.execution_status === "success"
      ? buildQueryPlotlyData(result.rows, result.chart, chartOverride, result.columns)
      : { data: [], layout: {}, note: "" };

  const numericStats =
    result && result.execution_status === "success"
      ? computeResultStats(result.rows, result.columns)
      : null;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[276px_1fr] gap-7 items-start">
      <aside className="space-y-5">
        {sheets.length > 1 && (
          <div className="ledger-panel p-4 space-y-3">
            <div>
              <p className="text-xs font-semibold text-ink">
                All sheets connected ({sheets.length})
              </p>
              <p className="text-[11px] text-shield-400 mt-0.5">
                Ask one question across any sheet — no switching needed.
              </p>
            </div>
            <div className="space-y-2.5 max-h-60 overflow-auto pr-1">
              {sheets.map((s) => (
                <details key={s.name} open={s.name === dataset.sheet_name} className="group">
                  <summary className="cursor-pointer flex items-center justify-between gap-2 text-xs list-none">
                    <span className="font-medium text-ink group-hover:text-ledger-700 truncate">
                      {s.name}
                    </span>
                    <span className="text-[11px] text-muted tabular-nums shrink-0">
                      {s.row_count} rows
                    </span>
                  </summary>
                  <ul className="mt-1.5 pl-2.5 border-l border-line space-y-0.5 text-[11px] text-muted">
                    {(s.columns || []).map((col) => (
                      <li key={col} className="truncate">
                        {col}
                      </li>
                    ))}
                  </ul>
                </details>
              ))}
            </div>
          </div>
        )}

        <div className="ledger-panel p-4">
          <p className="text-xs font-semibold text-ink mb-2.5">
            Active sheet columns
          </p>
          <ul className="space-y-1.5 text-xs">
            {(dataset.columns || []).map((c) => (
              <li key={c.id} className="flex items-center justify-between gap-2">
                <span className="text-ink truncate">{c.column_name}</span>
                <span className="text-muted shrink-0">
                  {c.confirmed_type || c.inferred_type}
                </span>
              </li>
            ))}
          </ul>
        </div>

        {/* Interactive Saved History */}
        <div className="ledger-panel p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-ink inline-flex items-center gap-1.5">
              <History className="w-3.5 h-3.5 text-ledger-700" />
              Recent questions
            </p>
            <span className="text-[11px] text-muted tabular-nums">{history.length}</span>
          </div>
          {history.length === 0 ? (
            <p className="text-xs text-muted">No saved questions yet.</p>
          ) : (
            <ul className="space-y-1.5 max-h-80 overflow-auto pr-1">
              {history.slice(0, 20).map((h) => {
                const isSelected = result?.query_id === h.id;
                const isRestoring = restoringId === h.id;
                return (
                  <li key={h.id}>
                    <button
                      type="button"
                      onClick={() => restoreSavedQuery(h.id, h.question)}
                      className={`w-full text-left rounded-md px-2.5 py-2 text-xs leading-snug transition-colors border ${
                        isSelected
                          ? "bg-ledger-50 border-ledger-200 text-ink"
                          : "border-transparent hover:bg-surface-muted text-ink/90"
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        <span
                          className={`mt-1.5 w-1.5 h-1.5 rounded-full shrink-0 ${
                            h.execution_status === "success"
                              ? "bg-shield-500"
                              : h.execution_status === "blocked"
                              ? "bg-risk-600"
                              : "bg-signal-600"
                          }`}
                        />
                        <div className="min-w-0 flex-1">
                          <p className="line-clamp-2">{h.question}</p>
                          <p className="text-[10px] text-muted mt-1 tabular-nums">
                            {isRestoring
                              ? "Loading saved result..."
                              : `${h.row_count ?? 0} rows • ${new Date(h.created_at).toLocaleDateString()}`}
                          </p>
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </aside>

      <div className="space-y-6 min-w-0">
        <form onSubmit={handleAsk} className="ledger-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label htmlFor="nl-question" className="text-sm font-semibold text-ink">
              Ask a question in English
            </label>
            {llmStatus && (
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
                aria-label="Model provider"
                className="ledger-input text-xs px-2.5 py-1.5"
              >
                {Object.entries(llmStatus.providers).map(([name, info]) => (
                  <option key={name} value={name}>
                    {name}
                    {info.configured ? "" : " (not configured)"}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              id="nl-question"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={
                suggestions[0] || "Ask anything about the columns in this dataset..."
              }
              className="ledger-input flex-1 px-3.5 py-2.5 text-sm"
            />
            <button
              type="submit"
              disabled={running || !question.trim()}
              className="cyan-cta-btn rounded-lg disabled:opacity-60 font-medium px-5 py-2.5 text-sm shrink-0"
            >
              {running ? "Analyzing..." : "Ask question"}
            </button>
          </div>

          <div className="space-y-2.5 pt-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs text-muted">
                <Sparkles className="w-3.5 h-3.5 text-ledger-700" />
                <span>
                  {suggestMeta.source === "llm"
                    ? `Suggested by AI (${suggestMeta.provider || provider}) from this dataset`
                    : "Suggested from this dataset’s columns"}
                </span>
              </div>
              <button
                type="button"
                onClick={() => loadSuggestions(provider)}
                disabled={suggestLoading}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-ledger-700 hover:underline disabled:opacity-60"
              >
                <RefreshCw className={`w-3 h-3 ${suggestLoading ? "animate-spin" : ""}`} />
                {suggestLoading ? "Generating..." : "Refresh AI ideas"}
              </button>
            </div>

            {suggestLoading && suggestions.length === 0 ? (
              <p className="text-xs text-muted">Reading dataset columns to suggest tailored questions...</p>
            ) : suggestions.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {suggestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => setQuestion(q)}
                    className="text-xs border border-line bg-paper hover:bg-ledger-50 hover:border-ledger-200 hover:text-ledger-700 text-muted px-2.5 py-1.5 rounded-md transition-colors text-left"
                  >
                    {q}
                  </button>
                ))}
              </div>
            ) : null}

            {suggestMeta.source === "schema_fallback" && suggestMeta.note && (
              <p className="text-[11px] text-muted/80">{suggestMeta.note}</p>
            )}
          </div>
        </form>

        {error && (
          <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
            {error}
          </div>
        )}

        {result && (
          <div className="space-y-5">
            <section className="ledger-panel p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  {result.validation_status === "approved" ? (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border bg-shield-50 border-shield-200 text-shield-400 font-medium">
                      <ShieldCheck className="w-3.5 h-3.5" />
                      Read-only query approved
                    </span>
                  ) : result.validation_status === "rejected" ? (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border bg-risk-50 border-risk-200 text-risk-700 font-medium">
                      <ShieldX className="w-3.5 h-3.5" />
                      Blocked before running
                    </span>
                  ) : (
                    <span className="inline-flex items-center px-2.5 py-1 rounded border bg-signal-50 border-signal-200 text-signal-700 font-medium capitalize">
                      {result.execution_status.replace(/_/g, " ")}
                    </span>
                  )}
                  <span className="text-muted tabular-nums">
                    {result.provider}, {result.latency_ms} ms
                  </span>
                </div>

                {(result.validated_sql || result.generated_sql) && (
                  <button
                    onClick={() => setShowSql((s) => !s)}
                    className="text-xs font-medium text-muted hover:text-ledger-700 inline-flex items-center gap-1"
                  >
                    {showSql ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                    {showSql ? "Hide SQL" : "Show SQL"}
                  </button>
                )}
              </div>

              {result.explanation && (
                <p className="text-sm text-ink leading-relaxed">{result.explanation}</p>
              )}
              {result.clarification_needed && (
                <p className="text-sm text-signal-700 bg-signal-50 border border-signal-200 rounded-md p-3">
                  {result.clarification_needed}
                </p>
              )}
              {result.error_message && (
                <p className="text-sm text-risk-700 bg-risk-50 border border-risk-200 rounded-md p-3">
                  {result.error_message}
                </p>
              )}
              {showSql && (result.validated_sql || result.generated_sql) && (
                <pre className="sql-block rounded-md p-4 text-xs font-mono overflow-x-auto leading-relaxed">
                  {result.validated_sql || result.generated_sql}
                </pre>
              )}
            </section>

            {result.execution_status === "success" && (
              <section className="ledger-panel p-5 space-y-5">
                {/* Summary KPI Strip */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-lg border border-line bg-paper/70 px-3.5 py-2.5">
                    <p className="text-[11px] text-muted">Rows returned</p>
                    <p className="text-lg font-semibold text-ink tabular-nums">
                      {result.row_count.toLocaleString()}
                    </p>
                  </div>
                  {numericStats && (
                    <>
                      <div className="rounded-lg border border-line bg-paper/70 px-3.5 py-2.5">
                        <p className="text-[11px] text-muted truncate">
                          Total {numericStats.column}
                        </p>
                        <p className="text-lg font-semibold text-ledger-700 tabular-nums">
                          {numericStats.sum.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                        </p>
                      </div>
                      <div className="rounded-lg border border-line bg-paper/70 px-3.5 py-2.5">
                        <p className="text-[11px] text-muted truncate">
                          Average {numericStats.column}
                        </p>
                        <p className="text-lg font-semibold text-ink tabular-nums">
                          {numericStats.avg.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                        </p>
                      </div>
                      <div className="rounded-lg border border-line bg-paper/70 px-3.5 py-2.5">
                        <p className="text-[11px] text-muted truncate">
                          Peak {numericStats.column}
                        </p>
                        <p className="text-lg font-semibold text-shield-400 tabular-nums">
                          {numericStats.max.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                        </p>
                      </div>
                    </>
                  )}
                </div>

                {/* Chart Controls + Export */}
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="inline-flex flex-wrap border border-line rounded-md overflow-hidden">
                    {[
                      { id: "bar", label: "Bar" },
                      { id: "hbar", label: "H-Bar" },
                      { id: "line", label: "Area Line" },
                      { id: "pie", label: "Donut" },
                      { id: "scatter", label: "Scatter" },
                      { id: "table", label: "Table" },
                    ].map((t) => {
                      const active = (chartOverride || result.chart?.chart_type) === t.id;
                      return (
                        <button
                          key={t.id}
                          onClick={() => setChartOverride(t.id)}
                          className={`text-xs px-3 py-1.5 border-r last:border-r-0 border-line transition-colors ${
                            active
                              ? "bg-ledger-600 text-white font-medium"
                              : "bg-surface text-muted hover:text-ink hover:bg-surface-muted"
                          }`}
                        >
                          {t.label}
                        </button>
                      );
                    })}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {pinnedQueryIds.includes(result.query_id) ? (
                      <button
                        type="button"
                        onClick={() => onNavigateTab?.("custom_dashboard")}
                        className="inline-flex items-center gap-1.5 rounded-md border border-shield-200 bg-shield-50 px-3 py-1.5 text-xs font-medium text-shield-400 transition-colors"
                      >
                        <Pin className="w-3.5 h-3.5" />
                        Pinned • View dashboard
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={pinningId === result.query_id}
                        onClick={() => handlePinToDashboard(result)}
                        className="inline-flex items-center gap-1.5 rounded-md border border-ledger-200 bg-ledger-50 hover:bg-ledger-100 disabled:opacity-60 px-3 py-1.5 text-xs font-semibold text-ledger-700 transition-colors"
                      >
                        <Pin className="w-3.5 h-3.5" />
                        {pinningId === result.query_id ? "Pinning..." : "Pin to dashboard"}
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() =>
                        exportRowsToCsv(
                          result.columns,
                          result.rows,
                          `${dataset.name.replace(/\s+/g, "_")}_result.csv`
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted px-3 py-1.5 text-xs font-medium text-ink transition-colors"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Export CSV
                    </button>
                  </div>
                </div>

                {result.chart?.chart_type === "kpi" && !chartOverride ? (
                  <div className="py-8 text-center border-y border-line">
                    <p className="text-xs text-muted">{result.chart.y?.[0]}</p>
                    <p className="text-4xl font-semibold tracking-tight text-ink tabular-nums mt-1.5">
                      {String(result.rows[0]?.[result.chart.y?.[0]])}
                    </p>
                  </div>
                ) : plotlySpec.data.length > 0 ? (
                  <div className="rounded-lg border border-line bg-paper/45 p-3">
                    <PlotlyChart data={plotlySpec.data} layout={plotlySpec.layout} />
                  </div>
                ) : plotlySpec.note ? (
                  <p className="rounded-md border border-line bg-paper px-3.5 py-2.5 text-xs text-muted">
                    {plotlySpec.note}
                  </p>
                ) : null}

                <div className="overflow-x-auto border border-line rounded-md">
                  <table className="min-w-full text-xs">
                    <thead>
                      <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                        {result.columns.map((c) => (
                          <th key={c} className="px-4 py-2.5 text-left whitespace-nowrap">
                            {c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line tabular-nums">
                      {result.rows.map((row, i) => (
                        <tr key={i} className="hover:bg-paper/60">
                          {result.columns.map((c) => (
                            <td key={c} className="px-4 py-2.5 whitespace-nowrap text-ink">
                              {row[c] === null ? "—" : String(row[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
