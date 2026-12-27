import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client.js";

function formatKpiValue(val, fmt) {
  if (typeof val !== "number") return String(val ?? "—");
  if (fmt === "currency") {
    return val.toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  return val.toLocaleString();
}

export default function DashboardOverviewTab({ dataset, onNavigateTab }) {
  const [kpis, setKpis] = useState([]);
  const [quality, setQuality] = useState(null);
  const [queries, setQueries] = useState([]);
  const [forecasts, setForecasts] = useState([]);

  useEffect(() => {
    Promise.allSettled([
      apiRequest(`/datasets/${dataset.id}/kpis`),
      apiRequest(`/datasets/${dataset.id}/quality-check`, { method: "POST" }),
      apiRequest(`/datasets/${dataset.id}/queries`),
      apiRequest(`/datasets/${dataset.id}/forecasts`),
    ]).then(([kpiRes, dqRes, qRes, fRes]) => {
      if (kpiRes.status === "fulfilled") setKpis(kpiRes.value.kpis || []);
      if (dqRes.status === "fulfilled") setQuality(dqRes.value);
      if (qRes.status === "fulfilled") setQueries(qRes.value || []);
      if (fRes.status === "fulfilled") setForecasts(fRes.value || []);
    });
  }, [dataset.id, dataset.active_version_id]);

  const insights = [];
  if (quality) {
    if (quality.issues.length > 0) {
      insights.push(
        `Quality score is ${quality.quality_score} out of 100 with ${quality.issues.length} issue group(s). Review the suggested fixes before finalizing reports.`
      );
    } else {
      insights.push("All automated data-quality checks passed with zero open issues.");
    }
  }
  if (forecasts.length > 0 && forecasts[0].rf_metrics_json?.comparison) {
    insights.push(forecasts[0].rf_metrics_json.comparison);
  } else if ((dataset.columns || []).some((c) => c.semantic_role === "date")) {
    insights.push("A date column is ready for forecasting. Compare a baseline with Random Forest in Forecast & explain.");
  }
  const confirmedCount = (dataset.columns || []).filter((c) => c.is_confirmed).length;
  if (confirmedCount < (dataset.columns || []).length) {
    insights.push(
      `${dataset.columns.length - confirmedCount} column(s) still use suggested meanings. Confirming them improves SQL accuracy.`
    );
  }

  return (
    <div className="space-y-8">
      {/* Open hairline-divided KPI ledger strip */}
      {kpis.length > 0 && (
        <section
          aria-label="Key figures"
          className="border-y border-line py-6 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-x-6 gap-y-5"
        >
          {kpis.map((k) => (
            <div key={k.label} className="min-w-0">
              <p className="text-xs text-muted truncate">{k.label}</p>
              <p className="text-[22px] font-semibold tracking-tight text-ink tabular-nums mt-1 truncate">
                {formatKpiValue(k.value, k.format)}
              </p>
            </div>
          ))}
        </section>
      )}

      {/* Three-column hairline summary band */}
      <section className="ledger-panel grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-line">
        <div className="p-6 flex flex-col justify-between gap-5">
          <div>
            <p className="text-sm font-medium text-muted">Data quality</p>
            <p className="text-3xl font-semibold tracking-tight text-ink tabular-nums mt-2">
              {quality ? `${quality.quality_score} / 100` : "—"}
            </p>
            <p className="text-sm text-muted mt-1.5 leading-relaxed">
              {quality
                ? `${quality.issues.length} issue group(s) detected on the active copy.`
                : "Running automated checks..."}
            </p>
          </div>
          <button
            onClick={() => onNavigateTab("quality")}
            className="text-left text-sm font-medium text-ledger-700 hover:text-ledger-600 underline underline-offset-2"
          >
            Review quality report
          </button>
        </div>

        <div className="p-6 flex flex-col justify-between gap-5">
          <div>
            <p className="text-sm font-medium text-muted">Questions asked</p>
            <p className="text-3xl font-semibold tracking-tight text-ink tabular-nums mt-2">
              {queries.length}
            </p>
            <p className="text-sm text-muted mt-1.5 leading-relaxed line-clamp-2">
              {queries[0]?.question ||
                "Ask a plain-English question about sales, products, or regions."}
            </p>
          </div>
          <button
            onClick={() => onNavigateTab("query")}
            className="text-left text-sm font-medium text-ledger-700 hover:text-ledger-600 underline underline-offset-2"
          >
            Ask a question
          </button>
        </div>

        <div className="p-6 flex flex-col justify-between gap-5">
          <div>
            <p className="text-sm font-medium text-muted">Sales forecast</p>
            <p className="text-3xl font-semibold tracking-tight text-ink tabular-nums mt-2">
              {forecasts[0]
                ? `RMSE ${forecasts[0].rf_metrics_json.rmse}`
                : "Not run"}
            </p>
            <p className="text-sm text-muted mt-1.5 leading-relaxed">
              {forecasts[0]
                ? `Baseline RMSE was ${forecasts[0].baseline_metrics_json.rmse}.`
                : "Run a chronological forecast to see error metrics and SHAP factors."}
            </p>
          </div>
          <button
            onClick={() => onNavigateTab("forecast")}
            className="text-left text-sm font-medium text-ledger-700 hover:text-ledger-600 underline underline-offset-2"
          >
            Open forecast
          </button>
        </div>
      </section>

      {/* Recommended next notes */}
      {insights.length > 0 && (
        <section className="rounded-lg bg-ledger-50 border border-ledger-200 px-6 py-5">
          <h2 className="text-sm font-semibold text-ledger-800 mb-2.5">
            Recommended next checks
          </h2>
          <ul className="space-y-2 text-sm text-ink leading-relaxed max-w-3xl">
            {insights.map((text, idx) => (
              <li key={idx} className="flex items-start gap-2.5">
                <span className="mt-2 w-1.5 h-1.5 rounded-full bg-ledger-600 shrink-0" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
