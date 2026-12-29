import React, { useEffect, useState } from "react";
import { Check, RefreshCw, RotateCcw } from "lucide-react";
import { apiRequest } from "../../api/client.js";

const SEV_STYLE = {
  high: "bg-risk-50 text-risk-700 border-risk-200",
  warning: "bg-signal-50 text-signal-700 border-signal-200",
  medium: "bg-signal-50 text-signal-700 border-signal-200",
  low: "bg-ledger-50 text-ledger-700 border-ledger-200",
  info: "bg-surface-muted text-muted border-line",
};

export default function QualityCleaningTab({ dataset, onDatasetUpdated }) {
  const [report, setReport] = useState(null);
  const [actions, setActions] = useState([]);
  const [preview, setPreview] = useState(null);
  const [pendingAction, setPendingAction] = useState(null);
  const [applying, setApplying] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadActions() {
    try {
      const list = await apiRequest(`/datasets/${dataset.id}/cleaning-actions`);
      setActions(list);
    } catch {
      // ignore initial empty
    }
  }

  async function runCheck() {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const data = await apiRequest(`/datasets/${dataset.id}/quality-check`, {
        method: "POST",
      });
      setReport(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runCheck();
    loadActions();
  }, [dataset.id]);

  async function handlePreview(suggestion) {
    setError("");
    setPreview(null);
    const req = {
      action_type: suggestion.action_type,
      column_name: suggestion.column_name || null,
      params: suggestion.params || {},
    };
    try {
      const p = await apiRequest(`/datasets/${dataset.id}/cleaning-preview`, {
        method: "POST",
        body: req,
      });
      setPendingAction(req);
      setPreview(p);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleApply() {
    if (!pendingAction || applying) return;
    setApplying(true);
    setError("");
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/cleaning-apply`, {
        method: "POST",
        body: pendingAction,
      });
      setNotice(`Applied to version ${res.new_version_number}: ${res.summary}`);
      setPreview(null);
      setPendingAction(null);
      const refreshed = await apiRequest(`/datasets/${dataset.id}`);
      onDatasetUpdated(refreshed);
      await runCheck();
      await loadActions();
    } catch (err) {
      setError(err.message);
    } finally {
      setApplying(false);
    }
  }

  async function handleUndo(actionId) {
    setError("");
    try {
      await apiRequest(
        `/datasets/${dataset.id}/cleaning-actions/${actionId}/undo`,
        { method: "POST" }
      );
      setNotice("Reverted to the previous copy. Your original file is untouched.");
      const refreshed = await apiRequest(`/datasets/${dataset.id}`);
      onDatasetUpdated(refreshed);
      await runCheck();
      await loadActions();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-8">
      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-md bg-ledger-50 border border-ledger-200 px-4 py-3 text-sm text-ledger-800 flex items-center gap-2">
          <Check className="w-4 h-4 text-ledger-600" />
          {notice}
        </div>
      )}

      {/* Score summary band */}
      <section className="ledger-panel grid grid-cols-1 lg:grid-cols-[240px_1fr] divide-y lg:divide-y-0 lg:divide-x divide-line">
        <div className="p-6">
          <p className="text-xs text-muted">Quality score (indicator)</p>
          <p className="text-4xl font-semibold tracking-tight text-ink tabular-nums mt-1">
            {report ? report.quality_score : "—"}
            <span className="text-base font-normal text-muted"> / 100</span>
          </p>
          <p className="text-xs text-muted mt-2">
            Engine: {report?.validation_engine || "waiting"}
          </p>
        </div>

        <div className="p-6 flex flex-col justify-between gap-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-xl">
              <h2 className="text-base font-semibold text-ink">
                Validation rules and scoring
              </h2>
              <p className="text-xs text-muted mt-1 leading-relaxed">
                {report?.score_formula ||
                  "Scan the active copy to inspect missing values, duplicates, formats, types, and outliers."}
              </p>
            </div>
            <button
              onClick={runCheck}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted disabled:opacity-60 text-ink text-sm font-medium px-3.5 py-2 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              {loading ? "Checking..." : "Check quality"}
            </button>
          </div>

          {report?.expectation_results?.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {report.expectation_results.map((exp, idx) => (
                <span
                  key={idx}
                  className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded border ${
                    exp.success
                      ? "bg-ledger-50 text-ledger-700 border-ledger-200"
                      : "bg-risk-50 text-risk-700 border-risk-200"
                  }`}
                >
                  {exp.column}: {exp.rule} ({exp.success ? "pass" : `${exp.unexpected_count} failed`})
                </span>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Preview box */}
      {preview && (
        <section className="rounded-lg bg-ledger-50 border border-ledger-200 p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <h3 className="text-sm font-semibold text-ledger-800">
                Preview change (not saved yet)
              </h3>
              <p className="text-sm text-ink">{preview.summary}</p>
              <p className="text-xs text-muted tabular-nums">
                Rows {preview.rows_before} to {preview.rows_after}, {preview.affected_count} affected. You can undo this later.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => {
                  setPreview(null);
                  setPendingAction(null);
                }}
                className="rounded-md border border-line-strong bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:bg-surface-muted"
              >
                Cancel
              </button>
              <button
                onClick={handleApply}
                disabled={applying}
                className="rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 px-4 py-2 text-sm font-medium text-white"
              >
                {applying ? "Applying..." : "Apply to new copy"}
              </button>
            </div>
          </div>

          {preview.sample_changes?.length > 0 && (
            <div className="bg-surface rounded-md border border-line overflow-hidden">
              <div className="divide-y divide-line text-xs max-h-48 overflow-auto tabular-nums">
                {preview.sample_changes.map((c, idx) => (
                  <div key={idx} className="px-4 py-2 flex items-center gap-3 text-ink">
                    <span className="text-muted w-16 shrink-0">Row {c.row}</span>
                    <span>{c.change || `${String(c.before)} to ${String(c.after)}`}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* Issues list */}
      <section className="ledger-panel overflow-hidden">
        <div className="px-5 py-4 border-b border-line">
          <h3 className="text-sm font-semibold text-ink tabular-nums">
            Issues found ({report?.issues?.length || 0})
          </h3>
        </div>
        {!report || report.issues.length === 0 ? (
          <p className="px-5 py-8 text-sm text-ledger-700">
            No data-quality issues found on the active copy.
          </p>
        ) : (
          <div className="divide-y divide-line">
            {report.issues.map((issue) => {
              const suggestion = issue.suggestion_json || {};
              const canPreview =
                suggestion.action_type && suggestion.action_type !== "review_only";
              return (
                <div
                  key={issue.id}
                  className="px-5 py-4 flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="space-y-1 max-w-2xl">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`text-xs font-medium px-2 py-0.5 rounded border capitalize ${
                          SEV_STYLE[issue.severity] || SEV_STYLE.info
                        }`}
                      >
                        {issue.severity}
                      </span>
                      {issue.details_json?.possible_returns && (
                        <span className="text-[11px] font-medium px-2 py-0.5 rounded border bg-signal-50 text-signal-700 border-signal-200">
                          Possible returns
                        </span>
                      )}
                      <span className="text-sm font-semibold text-ink capitalize">
                        {issue.issue_type.replace(/_/g, " ")}
                      </span>
                      {issue.column_name && (
                        <span className="text-xs px-2 py-0.5 rounded bg-surface-muted text-ink font-medium">
                          {issue.column_name}
                        </span>
                      )}
                      <span className="text-xs text-muted tabular-nums">
                        {issue.affected_count} affected
                      </span>
                    </div>
                    <p className="text-sm text-muted leading-relaxed">
                      {issue.details_json?.explanation}
                    </p>
                  </div>

                  {canPreview ? (
                    <button
                      onClick={() => handlePreview(suggestion)}
                      className="rounded-md border border-ledger-200 bg-ledger-50 hover:bg-ledger-100 text-ledger-700 text-sm font-medium px-3.5 py-2 shrink-0 transition-colors"
                    >
                      Preview fix
                    </button>
                  ) : (
                    <span className="text-xs text-muted shrink-0">
                      Review manually
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {actions.length > 0 && (
        <section className="ledger-panel overflow-hidden">
          <div className="px-5 py-3.5 border-b border-line">
            <h3 className="text-sm font-semibold text-ink">Cleaning history</h3>
          </div>
          <div className="divide-y divide-line">
            {actions.map((act) => (
              <div
                key={act.id}
                className="px-5 py-3.5 flex items-center justify-between gap-4 text-sm"
              >
                <div>
                  <p
                    className={`font-medium ${
                      act.is_reverted ? "line-through text-muted" : "text-ink"
                    }`}
                  >
                    {act.action_details_json?.summary || act.action_type}
                  </p>
                  <p className="text-xs text-muted mt-0.5 tabular-nums">
                    {new Date(act.created_at).toLocaleString()}
                  </p>
                </div>
                {act.is_reverted ? (
                  <span className="text-xs text-muted">Undone</span>
                ) : (
                  <button
                    onClick={() => handleUndo(act.id)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted px-3 py-1.5 text-xs font-medium text-ink"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Undo
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
