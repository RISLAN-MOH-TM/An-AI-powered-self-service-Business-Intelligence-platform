import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Database,
  FileJson,
  FileSpreadsheet,
  FileText,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import ThemeToggle from "./ThemeToggle.jsx";

export function LedgerMark({ size = 30 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <defs>
        <linearGradient id="biMarkGrad" x1="0" y1="0" x2="32" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#0284C7" />
          <stop offset="55%" stopColor="#0EA5E9" />
          <stop offset="100%" stopColor="#22D3EE" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#biMarkGrad)" />
      <rect
        x="0.75"
        y="0.75"
        width="30.5"
        height="30.5"
        rx="7.25"
        stroke="rgba(255,255,255,0.32)"
        strokeWidth="1.5"
      />
      <path
        d="M9 22V15.5M16 22V10M23 22V13"
        stroke="#FFFFFF"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <circle cx="23" cy="9.2" r="2" fill="#FFFFFF" />
    </svg>
  );
}

const STAGES = [
  { id: "ingest", label: "Upload & clean" },
  { id: "security", label: "3-gate SQL guard" },
  { id: "insights", label: "Ask & forecast" },
];

function StageIngestion() {
  const files = [
    { name: "sales.xlsx", icon: FileSpreadsheet, tint: "text-shield-400", delay: "0s" },
    { name: "orders.csv", icon: FileText, tint: "text-ledger-700", delay: "0.7s" },
    { name: "stock.json", icon: FileJson, tint: "text-ledger-600", delay: "1.4s" },
  ];
  const metrics = [
    { label: "Data ingestion", value: "100%" },
    { label: "Schema unification", value: "100%" },
    { label: "Quality & cleaning", value: "100%" },
    { label: "DuckDB ready", value: "100%" },
  ];

  return (
    <div className="animate-fade-stage space-y-5">
      <div className="stage-well relative h-44 rounded-xl overflow-hidden flex items-center justify-center">
        <svg
          className="absolute inset-0 w-full h-full pointer-events-none"
          viewBox="0 0 560 180"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="waveCyan" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(14,165,233,0)" />
              <stop offset="40%" stopColor="rgba(14,165,233,0.9)" />
              <stop offset="70%" stopColor="rgba(16,185,129,0.75)" />
              <stop offset="100%" stopColor="rgba(14,165,233,0)" />
            </linearGradient>
          </defs>
          <path
            d="M0 95 C 110 25, 190 155, 280 90 C 370 25, 450 145, 560 85"
            fill="none"
            stroke="url(#waveCyan)"
            strokeWidth="2"
            opacity="0.35"
          />
          <path
            d="M0 95 C 110 25, 190 155, 280 90 C 370 25, 450 145, 560 85"
            fill="none"
            stroke="url(#waveCyan)"
            strokeWidth="2.5"
            className="animate-data-flow"
          />
          <path
            d="M0 68 C 120 145, 210 30, 280 90 C 360 155, 445 38, 560 106"
            fill="none"
            stroke="url(#waveCyan)"
            strokeWidth="1.8"
            className="animate-data-flow"
            style={{ animationDelay: "-1.5s" }}
          />
        </svg>

        <div className="relative z-10 flex items-center gap-3 sm:gap-4 px-4">
          {files.map(({ name, icon: Icon, tint, delay }) => (
            <div
              key={name}
              style={{ animationDelay: delay }}
              className="file-node-tile animate-float-slow rounded-xl px-3.5 py-3 flex flex-col items-center gap-1.5 backdrop-blur-md"
            >
              <Icon className={`w-6 h-6 ${tint}`} />
              <span className="text-[11px] font-mono font-medium text-ink">{name}</span>
            </div>
          ))}
          <div className="hidden sm:flex items-center justify-center w-11 h-11 rounded-full border border-shield-200 bg-shield-50">
            <Database className="w-5 h-5 text-shield-400" />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {metrics.map((m) => (
          <div
            key={m.label}
            className="rounded-lg border border-line bg-surface px-3.5 py-2.5 space-y-2"
          >
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-3.5 h-3.5 text-shield-400" />
                {m.label}
              </span>
              <span className="font-mono text-ink font-medium tabular-nums">{m.value}</span>
            </div>
            <div className="h-1.5 rounded-full bg-surface-muted overflow-hidden">
              <div
                className="h-full w-full rounded-full"
                style={{ background: "var(--hero-grad)" }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function StageSecurity() {
  const gates = [
    { step: "Gate 1", title: "AST parsing", detail: "SQLGlot DuckDB syntax", icon: Sparkles },
    { step: "Gate 2", title: "Read-only policy", detail: "Blocks DELETE / DROP", icon: ShieldCheck },
    { step: "Gate 3", title: "Guardrails", detail: "Row limit & timeout", icon: Lock },
  ];

  return (
    <div className="animate-fade-stage space-y-5">
      <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
        {gates.map(({ step, title, detail, icon: Icon }) => (
          <div
            key={step}
            className="gate-card relative rounded-xl p-3.5 overflow-hidden"
          >
            <div
              className="absolute inset-x-0 top-0 h-[2px]"
              style={{ background: "var(--hero-grad)" }}
            />
            <Icon className="w-4 h-4 text-ledger-700 mb-2" />
            <p className="text-[10px] font-mono text-ledger-700 uppercase tracking-wider font-semibold">
              {step}
            </p>
            <p className="text-xs font-semibold text-ink mt-0.5">{title}</p>
            <p className="text-[11px] text-muted mt-0.5 leading-snug">{detail}</p>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-line bg-surface p-4 space-y-3 overflow-hidden">
        <div className="relative h-10 rounded-md border border-shield-200 bg-shield-50 px-3 flex items-center justify-between overflow-hidden">
          <span className="text-[11px] font-mono text-shield-400 font-medium relative z-10 flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
            SELECT category, SUM(revenue) ...
          </span>
          <span className="text-[10px] font-semibold uppercase tracking-wide text-shield-400 relative z-10">
            Approved
          </span>
          <span className="animate-packet-right absolute left-0 top-1/2 -translate-y-1/2 w-16 h-6 rounded-full bg-shield-500/25 blur-md pointer-events-none" />
        </div>

        <div className="relative h-10 rounded-md border border-risk-200 bg-risk-50 px-3 flex items-center justify-between overflow-hidden">
          <span className="text-[11px] font-mono text-risk-700 font-medium relative z-10 flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
            DROP TABLE uploaded_data;
          </span>
          <span className="text-[10px] font-semibold uppercase tracking-wide text-risk-700 relative z-10">
            Blocked
          </span>
          <span className="animate-packet-block absolute left-0 top-1/2 -translate-y-1/2 w-12 h-6 rounded-full bg-risk-600/25 blur-md pointer-events-none" />
        </div>
      </div>

      <p className="text-xs text-muted leading-relaxed">
        Every LLM output is treated as untrusted. Read-only DuckDB views isolate your data from the host filesystem.
      </p>
    </div>
  );
}

function StageInsights() {
  const bars = [
    { label: "Beverages", pct: 92, val: "48.9k" },
    { label: "Home", pct: 76, val: "41.2k" },
    { label: "Groceries", pct: 58, val: "31.4k" },
    { label: "Snacks", pct: 40, val: "21.3k" },
  ];

  return (
    <div className="animate-fade-stage space-y-4">
      <div className="rounded-xl border border-line bg-surface p-4 space-y-2.5">
        <p className="text-[11px] text-muted font-medium">English question</p>
        <p className="text-sm font-semibold text-ink">
          “Which product category generated the highest revenue?”
        </p>
        <pre className="sql-block rounded-lg px-3.5 py-2.5 text-[11px] font-mono overflow-x-auto leading-relaxed">
          {`SELECT category, ROUND(SUM(revenue), 2) AS total\nFROM uploaded_data GROUP BY category ORDER BY total DESC`}
        </pre>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-[1.25fr_0.9fr] gap-3">
        <div className="rounded-xl border border-line bg-surface p-4 space-y-2.5">
          <p className="text-xs font-semibold text-ink">Revenue by category</p>
          <div className="space-y-2">
            {bars.map((b) => (
              <div key={b.label} className="space-y-1">
                <div className="flex justify-between text-[11px] tabular-nums">
                  <span className="text-muted">{b.label}</span>
                  <span className="text-ink font-semibold">{b.val}</span>
                </div>
                <div className="h-2 rounded-full bg-surface-muted overflow-hidden">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${b.pct}%`, background: "var(--hero-grad)" }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="forecast-highlight-card rounded-xl p-4 flex flex-col justify-between gap-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-shield-400">
            <TrendingUp className="w-4 h-4" />
            Forecast + SHAP
          </div>
          <div>
            <p className="text-2xl font-display font-bold text-ink tabular-nums">
              +22.8%
            </p>
            <p className="text-[11px] text-muted mt-1 leading-snug">
              Random Forest RMSE improvement vs. naïve baseline on retail holdout.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AuthExperience({ children }) {
  const [stageIdx, setStageIdx] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setStageIdx((prev) => (prev + 1) % STAGES.length);
    }, 5200);
    return () => window.clearInterval(id);
  }, []);

  const current = STAGES[stageIdx].id;

  return (
    <div className="min-h-screen relative overflow-hidden bg-paper text-ink flex flex-col">
      {/* Theme-aware atmospheric background */}
      <div className="pointer-events-none fixed inset-0 cyber-grid-bg" />
      <div
        className="pointer-events-none fixed -top-40 -left-32 w-[560px] h-[560px] rounded-full blur-[120px] animate-pulse-glow"
        style={{ backgroundColor: "var(--glow-orb-1)" }}
      />
      <div
        className="pointer-events-none fixed -bottom-48 right-0 w-[620px] h-[620px] rounded-full blur-[130px] animate-pulse-glow"
        style={{ backgroundColor: "var(--glow-orb-2)", animationDelay: "-2.8s" }}
      />
      <div
        className="pointer-events-none fixed top-1/3 left-1/2 -translate-x-1/2 w-[500px] h-[220px] rounded-full blur-[110px]"
        style={{ backgroundColor: "var(--glow-orb-3)" }}
      />

      {/* Top header */}
      <header className="relative z-10 max-w-7xl w-full mx-auto px-6 lg:px-10 pt-6 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <LedgerMark size={32} />
          <div>
            <p className="font-display font-bold text-base tracking-tight text-ink leading-none">
              Self-Service BI
            </p>
            <p className="text-[11px] text-muted mt-0.5">
              Automated Data & Natural-Language Analytics
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="hidden sm:flex items-center gap-2 rounded-full border border-shield-200 bg-shield-50 px-3 py-1.5 text-[11px] font-medium text-shield-400">
            <span className="w-1.5 h-1.5 rounded-full bg-shield-500 animate-pulse" />
            SQLGlot + DuckDB Read-Only
          </div>
          <ThemeToggle />
        </div>
      </header>

      {/* Main split showcase + glass auth card */}
      <main className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-6 lg:px-10 py-10 grid grid-cols-1 lg:grid-cols-[1.15fr_0.85fr] gap-10 lg:gap-14 items-center">
        <section className="space-y-6">
          <div className="space-y-3 max-w-xl">
            <h1 className="font-display text-3xl sm:text-4xl lg:text-[44px] font-bold tracking-tight leading-[1.1] text-ink">
              Ask in English.{" "}
              <span className="auth-hero-gradient">
                Get instant insights.
              </span>
            </h1>
            <p className="text-sm sm:text-[15px] text-muted leading-relaxed">
              Upload CSV, Excel, or JSON files. Profile and clean on a reversible copy, query securely through SQLGlot and DuckDB, and forecast sales with SHAP explanations.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {STAGES.map((stage, idx) => {
              const active = idx === stageIdx;
              return (
                <button
                  key={stage.id}
                  type="button"
                  onClick={() => setStageIdx(idx)}
                  className={`px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors ${
                    active
                      ? "border-ledger-200 bg-ledger-100 text-ledger-700 font-semibold"
                      : "border-line bg-surface text-muted hover:text-ink hover:border-line-strong"
                  }`}
                >
                  {stage.label}
                </button>
              );
            })}
          </div>

          <div className="max-w-xl min-h-[290px]">
            {current === "ingest" && <StageIngestion />}
            {current === "security" && <StageSecurity />}
            {current === "insights" && <StageInsights />}
          </div>
        </section>

        <section className="w-full max-w-[430px] mx-auto lg:ml-auto lg:mr-0">
          <div className="glass-auth-card relative overflow-hidden p-7 sm:p-8">
            <div className="pointer-events-none absolute inset-x-0 top-0 h-[3px] bg-line overflow-hidden">
              <div
                className="h-full w-1/2 animate-beam-scan"
                style={{ background: "var(--hero-grad)" }}
              />
            </div>
            {children}
          </div>
        </section>
      </main>
    </div>
  );
}
