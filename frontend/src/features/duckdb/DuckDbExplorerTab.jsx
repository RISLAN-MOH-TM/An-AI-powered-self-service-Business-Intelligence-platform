import React, { useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Database,
  Download,
  Play,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { apiRequest } from "../../api/client.js";

function exportCsv(columns, rows, filename = "duckdb_result.csv") {
  if (!columns?.length || !rows?.length) return;
  const esc = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = [
    columns.map(esc).join(","),
    ...rows.map((r) => columns.map((c) => esc(r[c])).join(",")),
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function quoteIdent(name) {
  return /^[A-Za-z_][A-Za-z0-9_]*$/.test(name)
    ? name
    : `"${name.replace(/"/g, '""')}"`;
}

export default function DuckDbExplorerTab({ dataset }) {
  const [expanded, setExpanded] = useState(false);
  const [catalog, setCatalog] = useState(null);
  const [sql, setSql] = useState("SELECT * FROM uploaded_data LIMIT 15");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest(`/datasets/${dataset.id}/duckdb/catalog`)
      .then(setCatalog)
      .catch((err) => setError(err.message));
  }, [dataset.id, dataset.active_version_id]);

  async function runSql(queryText = sql) {
    if (!queryText.trim()) return;
    setRunning(true);
    setError("");
    setExpanded(true);
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/duckdb/sql`, {
        method: "POST",
        body: { sql: queryText },
      });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  function handleSelectView(viewName) {
    const q = `SELECT * FROM ${quoteIdent(viewName)} LIMIT 15`;
    setSql(q);
    runSql(q);
  }

  return (
    <section className="ledger-panel overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="w-full px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-left hover:bg-surface-muted/40 transition-colors"
      >
        <div className="flex items-center gap-2.5">
          <Database className="w-4 h-4 text-ledger-700 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-ink">
              DuckDB explorer{catalog?.version ? ` (v${catalog.version})` : ""}
            </p>
            <p className="text-[11px] text-muted">
              Read-only views: {(catalog?.views || []).length} · SQLGlot guarded · Max{" "}
              {catalog?.max_rows ?? 500} rows
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 text-xs font-medium text-muted">
          {expanded ? "Hide" : "Open console"}
          {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </span>
      </button>

      {expanded && (
        <div className="border-t border-line p-5 space-y-4">
          {error && (
            <div className="rounded-md bg-risk-50 border border-risk-200 px-3.5 py-2 text-xs text-risk-700">
              {error}
            </div>
          )}

          {/* Compact view chips */}
          {(catalog?.views || []).length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] text-muted">Views:</span>
              {catalog.views.map((v) => (
                <button
                  key={v.name}
                  type="button"
                  onClick={() => handleSelectView(v.name)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line bg-paper hover:border-ledger-200 hover:bg-ledger-50 px-2.5 py-1 text-[11px] font-mono text-ink transition-colors"
                >
                  <span>{v.name}</span>
                  <span className="text-muted font-sans tabular-nums">({v.row_count})</span>
                </button>
              ))}
            </div>
          )}

          {/* Compact SQL input */}
          <div className="space-y-2">
            <textarea
              rows={3}
              value={sql}
              onChange={(e) => setSql(e.target.value)}
              spellCheck={false}
              aria-label="DuckDB read-only SQL query"
              className="sql-block w-full rounded-lg p-3 text-xs font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-ledger-700/40"
              placeholder="SELECT * FROM uploaded_data LIMIT 15"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    const q = "SELECT COUNT(*) AS total_rows FROM uploaded_data";
                    setSql(q);
                    runSql(q);
                  }}
                  className="text-[11px] rounded border border-line bg-paper hover:bg-surface-muted px-2 py-1 text-muted hover:text-ink"
                >
                  Row count
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const q = "DELETE FROM uploaded_data";
                    setSql(q);
                    runSql(q);
                  }}
                  className="text-[11px] rounded border border-risk-200 bg-risk-50 px-2 py-1 text-risk-700"
                >
                  Test DELETE block
                </button>
              </div>
              <button
                type="button"
                disabled={running || !sql.trim()}
                onClick={() => runSql(sql)}
                className="cyan-cta-btn inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-semibold disabled:opacity-60"
              >
                <Play className="w-3.5 h-3.5" />
                {running ? "Running..." : "Run SQL"}
              </button>
            </div>
          </div>

          {result && (
            <div className="space-y-3 pt-1">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                {result.execution_status === "success" ? (
                  <span className="inline-flex items-center gap-1.5 text-shield-400 font-medium">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Approved · {result.row_count} rows · {result.latency_ms} ms
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-risk-700 font-medium">
                    <ShieldAlert className="w-3.5 h-3.5" />
                    {result.reason}
                  </span>
                )}
                {result.execution_status === "success" && result.rows?.length > 0 && (
                  <button
                    type="button"
                    onClick={() => exportCsv(result.columns, result.rows)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-ledger-700 hover:underline"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Export CSV
                  </button>
                )}
              </div>

              {result.execution_status === "success" && (
                <div className="overflow-x-auto border border-line rounded-md max-h-64">
                  <table className="min-w-full text-xs">
                    <thead className="sticky top-0 bg-surface-muted text-muted border-b border-line">
                      <tr>
                        {result.columns.map((c) => (
                          <th key={c} className="px-3 py-2 text-left font-medium whitespace-nowrap">
                            {c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line tabular-nums">
                      {result.rows.map((row, idx) => (
                        <tr key={idx} className="hover:bg-paper/60">
                          {result.columns.map((c) => (
                            <td key={c} className="px-3 py-1.5 whitespace-nowrap text-ink">
                              {row[c] === null ? "—" : String(row[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
