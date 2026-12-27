import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Database,
  FileSpreadsheet,
  FolderOpen,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  TrendingUp,
} from "lucide-react";
import { apiRequest } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";

const PIPELINE_STEPS = [
  {
    step: "01",
    title: "Upload & unify",
    detail: "CSV, multi-sheet Excel, or JSON files ingested into DuckDB automatically.",
    icon: FileSpreadsheet,
  },
  {
    step: "02",
    title: "Profile & clean",
    detail: "Detect blanks, duplicates, bad dates, and outliers on a reversible copy.",
    icon: ShieldCheck,
  },
  {
    step: "03",
    title: "Ask in English",
    detail: "AI writes SQL across all sheets, guarded by SQLGlot read-only validation.",
    icon: Sparkles,
  },
  {
    step: "04",
    title: "Forecast & explain",
    detail: "Random Forest vs. baseline predictions explained with SHAP feature impact.",
    icon: TrendingUp,
  },
];

export default function WorkspacesPage() {
  const { user } = useAuth();
  const [workspaces, setWorkspaces] = useState([]);
  const [llmStatus, setLlmStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [activeStep, setActiveStep] = useState(0);

  async function loadWorkspaces() {
    setLoading(true);
    setError("");
    try {
      const [rows, llm] = await Promise.all([
        apiRequest("/workspaces"),
        apiRequest("/llm/status").catch(() => null),
      ]);
      setWorkspaces(rows);
      setLlmStatus(llm);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadWorkspaces();
  }, []);

  useEffect(() => {
    const id = window.setInterval(() => {
      setActiveStep((prev) => (prev + 1) % PIPELINE_STEPS.length);
    }, 3000);
    return () => window.clearInterval(id);
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError("");
    try {
      const created = await apiRequest("/workspaces", {
        method: "POST",
        body: { name: name.trim(), description: description.trim() },
      });
      setWorkspaces((prev) => [created, ...prev]);
      setName("");
      setDescription("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(id) {
    if (!window.confirm("Delete this workspace and all its datasets?")) return;
    try {
      await apiRequest(`/workspaces/${id}`, { method: "DELETE" });
      setWorkspaces((prev) => prev.filter((ws) => ws.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  const totalDatasets = workspaces.reduce((sum, w) => sum + (w.dataset_count || 0), 0);
  const primaryWorkspace = workspaces[0];
  const firstName = (user?.full_name || "there").split(" ")[0];

  return (
    <div className="space-y-8">
      {/* Executive Welcome Hero + Live Stats */}
      <section className="ledger-panel relative overflow-hidden p-6 lg:p-8">
        <div
          className="pointer-events-none absolute -top-24 right-0 w-96 h-96 rounded-full blur-[100px] opacity-60 animate-pulse-glow"
          style={{ backgroundColor: "var(--glow-orb-1)" }}
        />
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2.5 max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-shield-200 bg-shield-50 px-3 py-1 text-[11px] font-medium text-shield-400">
              <span className="w-1.5 h-1.5 rounded-full bg-shield-500 animate-pulse" />
              Ready for analysis • Read-only SQLGlot + DuckDB active
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink">
              Welcome back,{" "}
              <span className="auth-hero-gradient">{firstName}</span>
            </h1>
            <p className="text-sm text-muted leading-relaxed">
              Turn raw spreadsheets into cleaned datasets, plain-English insights, interactive charts, and explainable retail forecasts — all inside one guided workspace.
            </p>
            {primaryWorkspace && (
              <div className="pt-1">
                <Link
                  to={`/workspaces/${primaryWorkspace.id}`}
                  className="cyan-cta-btn inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold"
                >
                  Open {primaryWorkspace.name}
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            )}
          </div>

          <div className="grid grid-cols-3 gap-3 shrink-0">
            <div className="rounded-xl border border-line bg-paper/75 px-4 py-3 text-center min-w-[100px]">
              <p className="text-2xl font-display font-bold text-ink tabular-nums">
                {workspaces.length}
              </p>
              <p className="text-[11px] text-muted mt-0.5">Workspaces</p>
            </div>
            <div className="rounded-xl border border-line bg-paper/75 px-4 py-3 text-center min-w-[100px]">
              <p className="text-2xl font-display font-bold text-ledger-700 tabular-nums">
                {totalDatasets}
              </p>
              <p className="text-[11px] text-muted mt-0.5">Datasets</p>
            </div>
            <div className="rounded-xl border border-line bg-paper/75 px-4 py-3 text-center min-w-[100px]">
              <p className="text-lg font-display font-bold text-shield-400 uppercase mt-1 truncate">
                {llmStatus?.active_provider || "AI"}
              </p>
              <p className="text-[11px] text-muted mt-0.5">Active LLM</p>
            </div>
          </div>
        </div>
      </section>

      {/* Animated How It Works Pipeline */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">
            How the platform works
          </h2>
          <p className="text-xs text-muted">
            Original files stay untouched. Multi-sheet Excel workbooks connect automatically.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          {PIPELINE_STEPS.map(({ step, title, detail, icon: Icon }, idx) => {
            const active = idx === activeStep;
            return (
              <button
                key={step}
                type="button"
                onClick={() => setActiveStep(idx)}
                className={`text-left rounded-xl p-4 border transition-all relative overflow-hidden ${
                  active
                    ? "gate-card border-ledger-200"
                    : "ledger-panel hover:border-line-strong"
                }`}
              >
                {active && (
                  <div
                    className="pointer-events-none absolute inset-x-0 top-0 h-[2px]"
                    style={{ background: "var(--hero-grad)" }}
                  />
                )}
                <div className="flex items-center justify-between mb-2.5">
                  <div
                    className={`w-8 h-8 rounded-lg flex items-center justify-center border ${
                      active
                        ? "bg-ledger-50 border-ledger-200 text-ledger-700"
                        : "bg-surface-muted border-line text-muted"
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                  </div>
                  <span className="text-[11px] font-mono text-muted">{step}</span>
                </div>
                <p className="text-sm font-semibold text-ink">{title}</p>
                <p className="text-xs text-muted mt-1 leading-relaxed">{detail}</p>
              </button>
            );
          })}
        </div>
      </section>

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}

      {/* Create Workspace + Existing Workspaces */}
      <section className="space-y-4">
        <form onSubmit={handleCreate} className="ledger-panel p-5 space-y-3">
          <p className="text-sm font-semibold text-ink">Create a new workspace</p>
          <div className="grid grid-cols-1 md:grid-cols-[1fr_1.4fr_auto] gap-3">
            <input
              type="text"
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Name, e.g. Retail sales 2026"
              className="ledger-input px-3 py-2 text-sm"
            />
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short note about the data inside (optional)"
              className="ledger-input px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center justify-center gap-1.5 rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 text-white font-medium px-4 py-2 text-sm transition-colors"
            >
              <Plus className="w-4 h-4" />
              {creating ? "Creating..." : "Create workspace"}
            </button>
          </div>
        </form>

        {loading ? (
          <p className="text-sm text-muted">Loading workspaces...</p>
        ) : workspaces.length === 0 ? (
          <div className="border border-dashed border-line-strong rounded-lg px-6 py-12 text-center">
            <FolderOpen className="w-8 h-8 text-muted mx-auto mb-2.5" />
            <p className="text-sm text-ink font-medium">No workspaces yet</p>
            <p className="text-sm text-muted mt-1">
              Create one above to upload your first spreadsheet.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {workspaces.map((ws) => (
              <div
                key={ws.id}
                className="ledger-panel p-5 flex flex-col justify-between gap-4 hover:border-line-strong transition-colors"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div className="w-9 h-9 rounded-lg bg-ledger-50 border border-ledger-200 text-ledger-700 flex items-center justify-center shrink-0">
                        <Database className="w-4 h-4" />
                      </div>
                      <Link
                        to={`/workspaces/${ws.id}`}
                        className="font-semibold text-ink hover:text-ledger-700 truncate"
                      >
                        {ws.name}
                      </Link>
                    </div>
                    <button
                      onClick={() => handleDelete(ws.id)}
                      className="text-muted hover:text-risk-600 p-1 rounded-md transition-colors shrink-0"
                      title="Delete workspace"
                      aria-label={`Delete ${ws.name}`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                  <p className="text-xs text-muted mt-3 leading-relaxed min-h-[2.2rem]">
                    {ws.description || "Upload CSV, Excel, or JSON datasets to begin."}
                  </p>
                </div>

                <div className="pt-3 border-t border-line flex items-center justify-between text-xs">
                  <span className="text-muted tabular-nums">
                    {ws.dataset_count} dataset{ws.dataset_count === 1 ? "" : "s"} •{" "}
                    {new Date(ws.created_at).toLocaleDateString()}
                  </span>
                  <Link
                    to={`/workspaces/${ws.id}`}
                    className="inline-flex items-center gap-1 font-semibold text-ledger-700 hover:underline"
                  >
                    Open
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
