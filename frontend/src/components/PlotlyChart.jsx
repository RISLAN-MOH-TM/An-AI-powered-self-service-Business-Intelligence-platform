import React, { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";
import { useTheme } from "../context/ThemeContext.jsx";

export const LEDGER_CHART_PALETTE = [
  "#0EA5E9",
  "#22D3EE",
  "#10B981",
  "#6366F1",
  "#F59E0B",
  "#EC4899",
  "#14B8A6",
  "#8B5CF6",
];

function toNumber(val) {
  if (typeof val === "number" && Number.isFinite(val)) return val;
  if (typeof val === "string" && val.trim() !== "") {
    const cleaned = val.replace(/,/g, "");
    const n = Number(cleaned);
    if (Number.isFinite(n)) return n;
  }
  return null;
}

function formatCompact(num) {
  if (!Number.isFinite(num)) return "";
  const abs = Math.abs(num);
  if (abs >= 1_000_000) return `${(num / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `${(num / 1_000).toFixed(1)}k`;
  return Number.isInteger(num) ? num.toString() : num.toFixed(1);
}

function inferAxes(rows, columns = []) {
  const cols = columns.length > 0 ? columns : Object.keys(rows[0] || {});
  const numericCols = [];
  const labelCols = [];

  for (const col of cols) {
    const nonNull = rows
      .map((r) => r[col])
      .filter((v) => v !== null && v !== undefined && v !== "");
    if (nonNull.length === 0) {
      labelCols.push(col);
      continue;
    }
    const allNumeric = nonNull.every((v) => toNumber(v) !== null);
    if (allNumeric) {
      numericCols.push(col);
    } else {
      labelCols.push(col);
    }
  }
  return {
    x: labelCols[0] || cols[0] || null,
    y: numericCols,
  };
}

export default function PlotlyChart({ data, layout = {}, height = 370 }) {
  const containerRef = useRef(null);
  const { theme } = useTheme();
  const isDark = theme === "dark";

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !data || data.length === 0) return;

    const isPie = data.some((t) => t.type === "pie");
    const gridColor = isDark ? "rgba(56, 189, 248, 0.10)" : "#E2EBF4";
    const lineColor = isDark ? "rgba(56, 189, 248, 0.24)" : "#CBD8E6";
    const textColor = isDark ? "#B7CDE3" : "#334A63";
    const legendColor = isDark ? "#9FB7CF" : "#475E78";

    const baseLayout = {
      autosize: true,
      height,
      margin: isPie
        ? { t: 28, r: 28, b: 48, l: 28 }
        : { t: 32, r: 24, b: 64, l: 66 },
      paper_bgcolor: "transparent",
      plot_bgcolor: "transparent",
      font: {
        family: '"Inter", system-ui, sans-serif',
        size: 12,
        color: textColor,
      },
      legend: {
        orientation: "h",
        y: isPie ? -0.06 : -0.24,
        x: 0.5,
        xanchor: "center",
        font: { size: 11, color: legendColor },
      },
      hovermode: isPie ? "closest" : "x unified",
      hoverlabel: {
        bgcolor: isDark ? "#0A1628" : "#0F1F33",
        bordercolor: isDark ? "#22D3EE" : "#0284C7",
        font: { color: "#FFFFFF", size: 12 },
      },
    };

    if (!isPie) {
      baseLayout.xaxis = {
        gridcolor: gridColor,
        linecolor: lineColor,
        zeroline: false,
        automargin: true,
      };
      baseLayout.yaxis = {
        gridcolor: gridColor,
        linecolor: lineColor,
        zeroline: false,
        automargin: true,
      };
    }

    const mergedLayout = { ...baseLayout, ...layout };
    if (isPie) {
      delete mergedLayout.xaxis;
      delete mergedLayout.yaxis;
    }

    Plotly.newPlot(el, data, mergedLayout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
    });

    return () => {
      Plotly.purge(el);
    };
  }, [data, layout, height, isDark]);

  return <div ref={containerRef} className="w-full" />;
}

export function buildQueryPlotlyData(
  rows,
  chartSpec,
  overrideType = null,
  columns = []
) {
  if (!rows || rows.length === 0) return { data: [], layout: {}, note: "" };
  const chartType = overrideType || chartSpec?.chart_type || "table";
  if (chartType === "table" || chartType === "kpi") {
    return { data: [], layout: {}, note: "" };
  }

  const inferred = inferAxes(rows, columns);
  const xKey = chartSpec?.x || inferred.x;
  const specY = Array.isArray(chartSpec?.y) ? chartSpec.y : [];
  const yKeys = specY.length > 0 ? specY : inferred.y;

  if (!yKeys.length) {
    return {
      data: [],
      layout: {},
      note: "This result has no numeric column to plot. View it as a table or ask for a count/sum.",
    };
  }

  if (chartType === "pie") {
    const labelKey = xKey || Object.keys(rows[0])[0];
    const valueKey = yKeys[0];
    const pairs = rows
      .map((r) => ({
        label:
          r[labelKey] === null || r[labelKey] === undefined
            ? "Blank"
            : String(r[labelKey]),
        val: toNumber(r[valueKey]),
      }))
      .filter((p) => p.val !== null && p.val > 0);

    if (pairs.length === 0) {
      return {
        data: [],
        layout: {},
        note: "Pie chart needs positive numeric values. Try Bar or Table view.",
      };
    }

    const topPairs = pairs.slice(0, 10);
    if (pairs.length > 10) {
      const rest = pairs.slice(10).reduce((acc, p) => acc + p.val, 0);
      topPairs.push({ label: "Other", val: Number(rest.toFixed(2)) });
    }
    const total = topPairs.reduce((acc, p) => acc + p.val, 0);

    return {
      data: [
        {
          type: "pie",
          hole: 0.56,
          labels: topPairs.map((p) => p.label),
          values: topPairs.map((p) => p.val),
          marker: {
            colors: LEDGER_CHART_PALETTE,
            line: { color: "rgba(5, 11, 20, 0.35)", width: 1.5 },
          },
          textinfo: "percent",
          textposition: "inside",
          insidetextorientation: "horizontal",
          hovertemplate: "<b>%{label}</b><br>%{value:,.2f} (%{percent})<extra></extra>",
          pull: topPairs.map((_, i) => (i === 0 ? 0.03 : 0)),
        },
      ],
      layout: {
        annotations: [
          {
            text: `<b>${formatCompact(total)}</b><br><span style="font-size:11px;opacity:0.75">Total</span>`,
            x: 0.5,
            y: 0.5,
            showarrow: false,
            font: { size: 18 },
          },
        ],
      },
      note: "",
    };
  }

  if (chartType === "hbar") {
    const labelKey = xKey || Object.keys(rows[0])[0];
    const valueKey = yKeys[0];
    const ordered = [...rows].reverse();
    return {
      data: [
        {
          type: "bar",
          orientation: "h",
          name: valueKey,
          y: ordered.map((r) => String(r[labelKey] ?? "Blank")),
          x: ordered.map((r) => toNumber(r[valueKey])),
          text: ordered.map((r) => formatCompact(toNumber(r[valueKey]) ?? NaN)),
          textposition: "outside",
          cliponaxis: false,
          marker: {
            color: ordered.map((_, idx) =>
              LEDGER_CHART_PALETTE[idx % LEDGER_CHART_PALETTE.length]
            ),
            opacity: 0.92,
          },
          hovertemplate: "<b>%{y}</b>: %{x:,.2f}<extra></extra>",
        },
      ],
      layout: {
        xaxis: { title: valueKey },
        yaxis: { automargin: true },
        margin: { t: 24, r: 52, b: 50, l: 140 },
        hovermode: "y unified",
      },
      note: "",
    };
  }

  if (chartType === "scatter") {
    const xNumKey = inferred.y[0] || xKey;
    const yNumKey = inferred.y[1] || yKeys[0];
    if (!xNumKey || !yNumKey) {
      return {
        data: [],
        layout: {},
        note: "Scatter plot needs two numeric columns.",
      };
    }
    return {
      data: [
        {
          type: "scatter",
          mode: "markers",
          x: rows.map((r) => toNumber(r[xNumKey]) ?? r[xNumKey]),
          y: rows.map((r) => toNumber(r[yNumKey]) ?? r[yNumKey]),
          marker: {
            color: LEDGER_CHART_PALETTE[0],
            size: 10,
            opacity: 0.85,
            line: { color: "#FFFFFF", width: 1 },
          },
          name: yNumKey,
          hovertemplate: `${xNumKey}: %{x:,.2f}<br>${yNumKey}: %{y:,.2f}<extra></extra>`,
        },
      ],
      layout: {
        xaxis: { title: xNumKey },
        yaxis: { title: yNumKey },
        hovermode: "closest",
      },
      note: "",
    };
  }

  if (chartType === "line" && xKey) {
    return {
      data: yKeys.map((yk, idx) => ({
        type: "scatter",
        mode: "lines+markers",
        name: yk,
        x: rows.map((r) => r[xKey]),
        y: rows.map((r) => toNumber(r[yk])),
        fill: idx === 0 ? "tozeroy" : "none",
        fillcolor: idx === 0 ? "rgba(14, 165, 233, 0.14)" : undefined,
        line: {
          color: LEDGER_CHART_PALETTE[idx % LEDGER_CHART_PALETTE.length],
          width: 2.75,
          shape: "spline",
          smoothing: 0.65,
        },
        marker: {
          size: 6,
          line: { color: "#0A1424", width: 1 },
        },
        hovertemplate: `<b>${yk}</b>: %{y:,.2f}<extra></extra>`,
      })),
      layout: { xaxis: { title: xKey }, yaxis: { title: yKeys.join(", ") } },
      note: "",
    };
  }

  // Polished Vertical Bar Chart with smart data labels
  const showLabels = rows.length <= 15 && yKeys.length === 1;
  return {
    data: yKeys.map((yk, idx) => ({
      type: "bar",
      name: yk,
      x: rows.map((r) => r[xKey]),
      y: rows.map((r) => toNumber(r[yk])),
      text: showLabels
        ? rows.map((r) => formatCompact(toNumber(r[yk]) ?? NaN))
        : undefined,
      textposition: showLabels ? "outside" : undefined,
      cliponaxis: false,
      marker: {
        color:
          yKeys.length === 1 && rows.length <= 8
            ? rows.map((_, rIdx) => LEDGER_CHART_PALETTE[rIdx % LEDGER_CHART_PALETTE.length])
            : LEDGER_CHART_PALETTE[idx % LEDGER_CHART_PALETTE.length],
        opacity: 0.92,
      },
      hovertemplate: `<b>%{x}</b><br>${yk}: %{y:,.2f}<extra></extra>`,
    })),
    layout: {
      barmode: yKeys.length > 1 ? "group" : "relative",
      bargap: 0.28,
      xaxis: { title: xKey || "" },
      yaxis: { title: yKeys.join(", ") },
    },
    note: "",
  };
}
