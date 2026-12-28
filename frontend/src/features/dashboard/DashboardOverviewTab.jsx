import React, { useEffect, useState } from "react";
import { ArrowRight, ShieldCheck, Sparkles, TrendingUp } from "lucide-react";
import { apiRequest } from "../../api/client.js";
import PlotlyChart, { LEDGER_CHART_PALETTE } from "../../components/PlotlyChart.jsx";

function formatKpiValue(val, fmt) {
  if (typeof val !== "number") return String(val ?? "—");
  if (Math.abs(val) >= 1_000_000) return `${(val / 1_000_000).toFixed(2)}M`;
  if (fmt === "currency") {
    return val.toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  return val.toLocaleString();
}

const ACCENT_TOPS = [
  "bg-ledger-700",
  "bg-shield-500",
  "bg-signal-600",
  "bg-ledger-500",
  "bg-indigo-400",
  "bg-cyan-400",
];

export default function DashboardOverviewTab({ dataset, onNavigateTab }) {
  const [kpis, setKpis] = useState([]);
  const [charts, setCharts] = useState({ trend: null, breakdowns: [] });
  const [quality, setQuality] = useState(null);
  const [queries, setQueries] = useState([]);
  const [forecasts, setForecasts] = useState([]);

  useEffect(() => {
    Promise.allSettled([
      apiRequest(`/datasets/${dataset.id}/kpis`),
      apiRequest(`/datasets/${dataset.id}/overview-charts`),
      apiRequest(`/datasets/${dataset.id}/quality-check`, { method: "POST" }),
      apiRequest(`/datasets/${dataset.id}/queries`),
      apiRequest(`/datasets/${dataset.id}/forecasts`),
    ]).then(([kpiRes, chRes, dqRes, qRes, fRes]) => {
      if (kpiRes.status === "fulfilled") setKpis(kpiRes.value.kpis || []);
      if (chRes.status === "fulfilled") setCharts(chRes.value || { trend: null, breakdowns: [] });
      if (dqRes.status === "fulfilled") setQuality(dqRes.value);
      if (qRes.status === "fulfilled") setQueries(qRes.value || []);
      if (fRes.status === "fulfilled") setForecasts(fRes.value || []);
    });
  }, [dataset.id, dataset.active_version_id]);

  const trend = charts?.trend;
  const breakdowns = charts?.breakdowns || [];

  const insights = [];
  if (quality) {
    if (quality.issues.length > 0) {
      insights.push(
        `Quality score is ${quality.quality_score}/100 with ${quality.issues.length} issue group(s) waiting for review.`
      );
    } else {
      insights.push("All automated data-quality checks passed cleanly.");
    }
  }
  if (forecasts.length > 0 && forecasts[0].rf_metrics_json?.comparison) {
    insights.push(forecasts[0].rf_metrics_json.comparison);
  }
  const confirmedCount = (dataset.columns || []).filter((c) => c.is_confirmed).length;
  if (confirmedCount < (dataset.columns || []).length) {
    insights.push(
      `${dataset.columns.length - confirmedCount} column(s) still use suggested meanings — confirm them to boost SQL accuracy.`
    );
  }

  return (
    <div className="space-y-5">
      {/* Row 1: Executive KPI Cards with Top Accent Stripes (Power BI / Qlik style) */}
      {kpis.length > 0 && (
        <section
          aria-label="Key figures"
          className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5"
        >
          {kpis.map((k, idx) => (
            <div
              key={k.label}
              className="ledger-panel relative overflow-hidden p-4 flex flex-col justify-between"
            >
              <div
                className={`absolute inset-x-0 top-0 h-[3px] ${
                  ACCENT_TOPS[idx % ACCENT_TOPS.length]
                }`}
              />
              <p className="text-[11px] font-medium text-muted truncate mt-0.5">
                {k.label}
              </p>
              <p className="font-display text-2xl font-bold tracking-tight text-ink tabular-nums mt-2 truncate">
                {formatKpiValue(k.value, k.format)}
              </p>
            </div>
          ))}
        </section>
      )}

      {/* Row 2: Full-Width Primary Trend Chart */}
      {trend && trend.rows?.length > 1 && (
        <section className="ledger-panel p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2 mb-2">
            <div>
              <h3 className="text-sm font-semibold text-ink">{trend.title}</h3>
              <p className="text-[11px] text-muted">{trend.subtitle}</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab("forecast")}
              className="text-xs font-medium text-ledger-700 hover:underline inline-flex items-center gap-1"
            >
              Forecast ahead
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>
          <PlotlyChart
            data={[
              {
                type: "scatter",
                mode: "lines+markers",
                name: trend.metric_label,
                x: trend.rows.map((r) => r[trend.x_key]),
                y: trend.rows.map((r) => r[trend.y_key]),
                fill: "tozeroy",
                fillcolor: "rgba(14, 165, 233, 0.14)",
                line: { color: "#0EA5E9", width: 2.6, shape: "spline", smoothing: 0.6 },
                marker: { size: 6, color: "#22D3EE" },
                hovertemplate: "<b>%{x}</b><br>%{y:,.2f}<extra></extra>",
              },
            ]}
            layout={{
              margin: { t: 18, r: 20, b: 44, l: 58 },
              yaxis: { title: trend.metric_label },
            }}
            height={290}
          />
        </section>
      )}

      {/* Row 3: Two-Column Horizontal Category Breakdown Charts */}
      {breakdowns.length > 0 && (
        <section
          className={`grid grid-cols-1 ${
            breakdowns.length > 1 ? "lg:grid-cols-2" : ""
          } gap-4`}
        >
          {breakdowns.map((bd, bIdx) => {
            const ordered = [...bd.rows].reverse();
            return (
              <div key={bd.title} className="ledger-panel p-5">
                <div className="mb-2">
                  <h3 className="text-sm font-semibold text-ink">{bd.title}</h3>
                  <p className="text-[11px] text-muted">{bd.subtitle}</p>
                </div>
                <PlotlyChart
                  data={[
                    {
                      type: "bar",
                      orientation: "h",
                      y: ordered.map((r) => String(r.label)),
                      x: ordered.map((r) => r.value),
                      text: ordered.map((r) =>
                        typeof r.value === "number"
                          ? r.value >= 1000
                            ? `${(r.value / 1000).toFixed(1)}k`
                            : r.value.toLocaleString()
                          : ""
                      ),
                      textposition: "outside",
                      cliponaxis: false,
                      marker: {
                        color: LEDGER_CHART_PALETTE[bIdx % LEDGER_CHART_PALETTE.length],
                        opacity: 0.9,
                      },
                      hovertemplate: "<b>%{y}</b>: %{x:,.2f}<extra></extra>",
                    },
                  ]}
                  layout={{
                    margin: { t: 12, r: 48, b: 36, l: 125 },
                    yaxis: { automargin: true },
                    hovermode: "y unified",
                  }}
                  height={260}
                />
              </div>
            );
          })}
        </section>
      )}

      {/* Row 4: Three-Column BI Status Strip */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <button
          type="button"
          onClick={() => onNavigateTab("quality")}
          className="ledger-panel p-5 text-left hover:border-line-strong transition-colors flex flex-col justify-between gap-3"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Data quality score</span>
            <ShieldCheck className="w-4 h-4 text-shield-400" />
          </div>
          <div>
            <p className="font-display text-3xl font-bold text-ink tabular-nums">
              {quality ? `${quality.quality_score}` : "—"}
              <span className="text-sm font-normal text-muted"> / 100</span>
            </p>
            <p className="text-xs text-muted mt-1">
              {quality ? `${quality.issues.length} issue group(s) detected` : "Checking..."}
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab("query")}
          className="ledger-panel p-5 text-left hover:border-line-strong transition-colors flex flex-col justify-between gap-3"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">AI questions asked</span>
            <Sparkles className="w-4 h-4 text-ledger-700" />
          </div>
          <div>
            <p className="font-display text-3xl font-bold text-ink tabular-nums">
              {queries.length}
            </p>
            <p className="text-xs text-muted mt-1 truncate">
              {queries[0]?.question || "Click to ask in English"}
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab("forecast")}
          className="ledger-panel p-5 text-left hover:border-line-strong transition-colors flex flex-col justify-between gap-3"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Latest forecast RMSE</span>
            <TrendingUp className="w-4 h-4 text-signal-600" />
          </div>
          <div>
            <p className="font-display text-3xl font-bold text-ink tabular-nums">
              {forecasts[0] ? forecasts[0].rf_metrics_json.rmse : "Not run"}
            </p>
            <p className="text-xs text-muted mt-1">
              {forecasts[0]
                ? `Baseline RMSE ${forecasts[0].baseline_metrics_json.rmse}`
                : "Run Random Forest + SHAP"}
            </p>
          </div>
        </button>
      </section>

      {/* Compact Actionable Insights Strip */}
      {insights.length > 0 && (
        <section className="rounded-xl bg-ledger-50 border border-ledger-200 px-5 py-4">
          <p className="text-xs font-semibold text-ledger-700 mb-2">
            Recommended next steps
          </p>
          <ul className="flex flex-wrap gap-x-6 gap-y-1.5 text-xs text-ink">
            {insights.map((text, idx) => (
              <li key={idx} className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-ledger-700 shrink-0" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
