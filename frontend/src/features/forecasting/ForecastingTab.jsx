import React, { useEffect, useState } from "react";
import { Info } from "lucide-react";
import { apiRequest } from "../../api/client.js";
import PlotlyChart from "../../components/PlotlyChart.jsx";

const FEATURE_LABELS = {
  lag_1: "Previous period value",
  lag_2: "2 periods ago",
  lag_3: "3 periods ago",
  lag_4: "4 weeks ago (monthly cycle)",
  lag_7: "Same day last week",
  lag_12: "Same month last year",
  rolling_mean_3: "Recent 3-period average",
  rolling_std_3: "Recent 3-period volatility",
  rolling_mean_7: "Recent 7-day average",
  day_of_week: "Day of the week",
  is_weekend: "Weekend indicator",
  month: "Month of year",
  quarter: "Quarter of year",
  trend_index: "Overall time trend",
};

function describeFeature(name) {
  return FEATURE_LABELS[name] || name.replace(/_/g, " ");
}

export default function ForecastingTab({ dataset }) {
  const columns = dataset.columns || [];
  const dateCandidates = columns.filter(
    (c) =>
      c.semantic_role === "date" ||
      ["date", "datetime"].includes(c.confirmed_type || c.inferred_type)
  );
  const numericCandidates = columns.filter(
    (c) =>
      ["integer", "float"].includes(c.confirmed_type || c.inferred_type) &&
      c.semantic_role !== "identifier"
  );

  const defaultDate = dateCandidates[0]?.column_name || columns[0]?.column_name || "";
  const defaultTarget =
    numericCandidates.find((c) => c.semantic_role === "revenue")?.column_name ||
    numericCandidates[0]?.column_name ||
    "__row_count__";

  const [dateCol, setDateCol] = useState(defaultDate);
  const [targetCol, setTargetCol] = useState(defaultTarget);
  const [frequency, setFrequency] = useState("D");
  const [horizon, setHorizon] = useState(14);
  const [running, setRunning] = useState(false);
  const [run, setRun] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setDateCol(defaultDate);
    setTargetCol(defaultTarget);
    setError("");
    setRun(null);
    apiRequest(`/datasets/${dataset.id}/forecasts`)
      .then((list) => {
        if (list.length > 0) setRun(list[0]);
      })
      .catch(() => {});
  }, [dataset.id, dataset.sheet_name]);

  async function handleRun(e) {
    e.preventDefault();
    setRunning(true);
    setError("");
    try {
      const res = await apiRequest(`/datasets/${dataset.id}/forecast`, {
        method: "POST",
        body: {
          date_column: dateCol,
          target_column: targetCol,
          frequency,
          horizon: Number(horizon),
          test_ratio: 0.2,
        },
      });
      setRun(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  const forecastTraces = run
    ? [
        {
          type: "scatter",
          mode: "lines",
          name: "Historical actual",
          x: run.forecast_series_json.history.map((p) => p.date),
          y: run.forecast_series_json.history.map((p) => p.actual),
          line: { color: "#647A92", width: 1.8 },
        },
        {
          type: "scatter",
          mode: "lines+markers",
          name: "Baseline (test)",
          x: run.forecast_series_json.test_evaluation.map((p) => p.date),
          y: run.forecast_series_json.test_evaluation.map((p) => p.baseline),
          line: { color: "#F59E0B", width: 1.8, dash: "dot" },
          marker: { size: 4 },
        },
        {
          type: "scatter",
          mode: "lines+markers",
          name: "Random Forest (test)",
          x: run.forecast_series_json.test_evaluation.map((p) => p.date),
          y: run.forecast_series_json.test_evaluation.map((p) => p.random_forest),
          line: { color: "#0EA5E9", width: 2.3 },
          marker: { size: 4 },
        },
        {
          type: "scatter",
          mode: "lines+markers",
          name: `Forecast (+${run.horizon})`,
          x: run.forecast_series_json.future.map((p) => p.date),
          y: run.forecast_series_json.future.map((p) => p.predicted),
          line: { color: "#10B981", width: 2.6 },
          marker: { size: 5 },
        },
      ]
    : [];

  const shapGlobal = run?.shap_summary_json?.global_importance || [];
  const shapGlobalTraces = shapGlobal.length
    ? [
        {
          type: "bar",
          orientation: "h",
          x: [...shapGlobal].reverse().map((s) => s.mean_abs_shap),
          y: [...shapGlobal].reverse().map((s) => describeFeature(s.feature)),
          marker: { color: "#0EA5E9" },
          name: "Mean absolute SHAP",
        },
      ]
    : [];

  const sampleExp = run?.shap_summary_json?.sample_explanation;
  const dqNotes = run?.rf_metrics_json?.data_quality_notes || {};
  const topDriver = shapGlobal[0];
  const secondDriver = shapGlobal[1];

  return (
    <div className="space-y-8">
      <form onSubmit={handleRun} className="ledger-panel p-5 space-y-4">
        <div className="max-w-2xl">
          <h2 className="text-base font-semibold text-ink">
            Sales forecast and SHAP explanation
          </h2>
          <p className="text-sm text-muted mt-0.5">
            Splits your history chronologically and compares Random Forest against a simple persistence baseline using past data only.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_0.8fr_0.65fr_auto] gap-3 items-end">
          <div>
            <label className="block text-xs font-medium text-muted mb-1">
              Date column
            </label>
            <select
              value={dateCol}
              onChange={(e) => setDateCol(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm"
            >
              {columns.map((c) => (
                <option key={c.id} value={c.column_name}>
                  {c.column_name} ({c.confirmed_type || c.inferred_type})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-muted mb-1">
              Value to forecast
            </label>
            <select
              value={targetCol}
              onChange={(e) => setTargetCol(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm"
            >
              <option value="__row_count__">Record count (rows per period)</option>
              {columns.map((c) => (
                <option key={c.id} value={c.column_name}>
                  {c.column_name} ({c.confirmed_type || c.inferred_type})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-muted mb-1">
              Frequency
            </label>
            <select
              value={frequency}
              onChange={(e) => setFrequency(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm"
            >
              <option value="D">Daily</option>
              <option value="W">Weekly</option>
              <option value="M">Monthly</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-muted mb-1">
              Periods ahead
            </label>
            <input
              type="number"
              min={1}
              max={90}
              value={horizon}
              onChange={(e) => setHorizon(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm tabular-nums"
            />
          </div>
          <button
            type="submit"
            disabled={running}
            className="rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 text-white font-medium px-5 py-2 text-sm transition-colors"
          >
            {running ? "Training..." : "Run forecast"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}

      {/* Always-visible working guide before first run */}
      {!run && (
        <section className="ledger-panel p-6 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Info className="w-4 h-4 text-ledger-700" />
            How Forecast & explain works
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
            {[
              {
                title: "1. Aggregate history",
                body: "Rows are grouped by your chosen date column into daily, weekly, or monthly totals.",
              },
              {
                title: "2. Past-only features",
                body: "Creates lag values, rolling averages, and calendar flags using past periods only (no future leakage).",
              },
              {
                title: "3. Compare 2 models",
                body: "Trains a Random Forest model and compares its MAE and RMSE against a simple naïve persistence baseline on the newest 20% of dates.",
              },
              {
                title: "4. Explain with SHAP",
                body: "Shows which historical signals pushed predictions higher or lower overall and for the latest test date.",
              },
            ].map((item) => (
              <div
                key={item.title}
                className="rounded-lg border border-line bg-paper/60 p-4 space-y-1.5"
              >
                <p className="font-semibold text-ink">{item.title}</p>
                <p className="text-muted leading-relaxed">{item.body}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {run && (
        <div className="space-y-8">
          {/* Metric comparison strip */}
          <section className="ledger-panel grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-line">
            <div className="p-5">
              <p className="text-xs text-muted">Persistence baseline</p>
              <div className="mt-2.5 flex gap-8 tabular-nums">
                <div>
                  <p className="text-xs text-muted">MAE</p>
                  <p className="text-xl font-semibold text-ink">
                    {run.baseline_metrics_json.mae}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted">RMSE</p>
                  <p className="text-xl font-semibold text-ink">
                    {run.baseline_metrics_json.rmse}
                  </p>
                </div>
              </div>
            </div>

            <div className="p-5">
              <p className="text-xs text-ledger-700 font-semibold">
                Random Forest ({run.rf_metrics_json.n_estimators || 200} trees)
              </p>
              <div className="mt-2.5 flex gap-8 tabular-nums">
                <div>
                  <p className="text-xs text-muted">MAE</p>
                  <p className="text-xl font-semibold text-ink">
                    {run.rf_metrics_json.mae}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted">RMSE</p>
                  <p className="text-xl font-semibold text-ink">
                    {run.rf_metrics_json.rmse}
                  </p>
                </div>
              </div>
            </div>

            <div className="p-5 forecast-highlight-card flex flex-col justify-center">
              <p className="text-xs font-semibold text-shield-400">Evaluation summary</p>
              <p className="text-sm text-ink mt-1 leading-relaxed">
                {run.rf_metrics_json.comparison}
              </p>
            </div>
          </section>

          {/* Plain-English Working Explanation */}
          <section className="ledger-panel p-5 grid grid-cols-1 lg:grid-cols-3 gap-5 text-xs leading-relaxed">
            <div className="space-y-1.5">
              <p className="font-semibold text-ink">What these errors mean</p>
              <p className="text-muted">
                On average, Random Forest was off by{" "}
                <strong className="text-ink tabular-nums">
                  {run.rf_metrics_json.mae}
                </strong>{" "}
                <span className="text-ink">{run.target_column}</span> units per period (<strong>MAE</strong>).{" "}
                <strong>RMSE</strong> ({run.rf_metrics_json.rmse}) penalizes larger spikes more strongly. Lower is better.
              </p>
            </div>

            <div className="space-y-1.5">
              <p className="font-semibold text-ink">How the data was split</p>
              <p className="text-muted tabular-nums">
                Trained on the oldest{" "}
                <strong className="text-ink">{run.rf_metrics_json.train_periods}</strong> periods and tested strictly chronologically on the newest{" "}
                <strong className="text-ink">{run.rf_metrics_json.test_periods}</strong> periods.
                Dropped {dqNotes.invalid_dates_dropped ?? 0} invalid date(s),{" "}
                {dqNotes.invalid_targets_dropped ?? 0} invalid value(s), and filled{" "}
                {dqNotes.missing_periods_filled_zero ?? 0} gap period(s) with 0.
              </p>
            </div>

            <div className="space-y-1.5">
              <p className="font-semibold text-ink">Key forecast drivers (SHAP)</p>
              <p className="text-muted">
                {topDriver ? (
                  <>
                    The strongest signal was{" "}
                    <strong className="text-ink">
                      {describeFeature(topDriver.feature)}
                    </strong>{" "}
                    (average impact ±{topDriver.mean_abs_shap} units)
                    {secondDriver
                      ? `, followed by ${describeFeature(secondDriver.feature)} (±${secondDriver.mean_abs_shap}).`
                      : "."}
                  </>
                ) : (
                  "Run a forecast to compute SHAP drivers."
                )}
              </p>
            </div>
          </section>

          <section className="ledger-panel p-5">
            <h3 className="text-sm font-semibold text-ink mb-2">
              Actual sales, test evaluation, and projected horizon
            </h3>
            <PlotlyChart
              data={forecastTraces}
              layout={{
                xaxis: { title: "Date" },
                yaxis: {
                  title: run.target_column === "__row_count__" ? "Record count" : run.target_column,
                },
              }}
              height={370}
            />
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="ledger-panel p-5">
              <h3 className="text-sm font-semibold text-ink mb-1">
                Feature impact across predictions (SHAP)
              </h3>
              <p className="text-xs text-muted mb-3">
                Longer bars mean that past signal had a larger influence on the model’s prediction.
              </p>
              <PlotlyChart
                data={shapGlobalTraces}
                layout={{
                  xaxis: { title: "Mean absolute contribution" },
                  yaxis: { automargin: true },
                  margin: { t: 16, r: 20, b: 46, l: 175 },
                }}
                height={310}
              />
            </div>

            <div className="ledger-panel p-5 flex flex-col justify-between gap-4">
              <div className="space-y-3">
                <div>
                  <h3 className="text-sm font-semibold text-ink">
                    Latest prediction breakdown ({sampleExp?.period})
                  </h3>
                  <p className="text-xs text-muted mt-1 leading-relaxed">
                    Starting from the training average (<strong>{sampleExp?.base_value}</strong>), each factor below pushed this prediction up (green) or down (red) to reach{" "}
                    <strong className="text-ink">{sampleExp?.prediction}</strong>.
                  </p>
                </div>

                {sampleExp && (
                  <>
                    <div className="flex flex-wrap gap-5 text-xs text-muted tabular-nums border-b border-line pb-3">
                      <span>
                        Base <strong className="text-ink">{sampleExp.base_value}</strong>
                      </span>
                      <span>
                        Predicted <strong className="text-ink">{sampleExp.prediction}</strong>
                      </span>
                      {sampleExp.actual !== null && (
                        <span>
                          Actual <strong className="text-ink">{sampleExp.actual}</strong>
                        </span>
                      )}
                    </div>
                    <div className="divide-y divide-line max-h-56 overflow-auto tabular-nums">
                      {sampleExp.contributions.slice(0, 8).map((c) => (
                        <div
                          key={c.feature}
                          className="py-2 flex items-center justify-between gap-3 text-xs"
                        >
                          <span className="text-ink">
                            {describeFeature(c.feature)}{" "}
                            <span className="text-muted">({c.feature_value})</span>
                          </span>
                          <span
                            className={`font-semibold shrink-0 ${
                              c.shap_value >= 0 ? "text-shield-400" : "text-risk-700"
                            }`}
                          >
                            {c.shap_value >= 0 ? `+${c.shap_value}` : c.shap_value}
                          </span>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
              <p className="text-xs text-muted border-t border-line pt-3 leading-relaxed">
                {run.shap_summary_json?.disclaimer}
              </p>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
