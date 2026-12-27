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

function inferAxes(rows, columns = []) {
  const cols = columns.length > 0 ? columns : Object.keys(rows[0] || {});
  const numericCols = [];
  const labelCols = [];

  for (const col of cols) {
    const nonNull = rows.map((r) => r[col]).filter((v) => v !== null && v !== undefined && v !== "");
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

export default function PlotlyChart({ data, layout = {}, height = 340 }) {
  const containerRef = useRef(null);
  const { theme } = useTheme();
  const isDark = theme === "dark";

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !data || data.length === 0) return;

    const isPie = data.some((t) => t.type === "pie");
    const gridColor = isDark ? "rgba(56, 189, 248, 0.10)" : "#E2EBF4";
    const lineColor = isDark ? "rgba(56, 189, 248, 0.24)" : "#CBD8E6";
    const textColor = isDark ? "#A8C0D6" : "#334A63";
    const legendColor = isDark ? "#9FB7CF" : "#475E78";

    const baseLayout = {
      autosize: true,
      height,
      margin: isPie
        ? { t: 24, r: 24, b: 40, l: 24 }
        : { t: 28, r: 20, b: 52, l: 58 },
      paper_bgcolor: "transparent",
      plot_bgcolor: "transparent",
      font: {
        family: '"Inter", system-ui, sans-serif',
        size: 12,
        color: textColor,
      },
      legend: {
        orientation: "h",
        y: isPie ? -0.05 : -0.22,
        font: { size: 11, color: legendColor },
      },
      hoverlabel: {
        bgcolor: isDark ? "#0D1B2E" : "#0F1F33",
        bordercolor: isDark ? "#22D3EE" : "#0284C7",
        font: { color: "#FFFFFF", size: 12 },
      },
    };

    if (!isPie) {
      baseLayout.xaxis = {
        gridcolor: gridColor,
        linecolor: lineColor,
        zeroline: false,
      };
      baseLayout.yaxis = {
        gridcolor: gridColor,
        linecolor: lineColor,
        zeroline: false,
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
        label: r[labelKey] === null || r[labelKey] === undefined ? "Blank" : String(r[labelKey]),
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

    // Group long tails past 10 slices so the pie stays legible
    const topPairs = pairs.slice(0, 10);
    if (pairs.length > 10) {
      const rest = pairs.slice(10).reduce((acc, p) => acc + p.val, 0);
      topPairs.push({ label: "Other", val: Number(rest.toFixed(2)) });
    }

    return {
      data: [
        {
          type: "pie",
          hole: 0.48,
          labels: topPairs.map((p) => p.label),
          values: topPairs.map((p) => p.val),
          marker: { colors: LEDGER_CHART_PALETTE },
          textinfo: "label+percent",
          hovertemplate: "%{label}: %{value:,} (%{percent})<extra></extra>",
        },
      ],
      layout: {},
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
          marker: { color: LEDGER_CHART_PALETTE[0], size: 8, opacity: 0.9 },
          name: yNumKey,
        },
      ],
      layout: { xaxis: { title: xNumKey }, yaxis: { title: yNumKey } },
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
        line: {
          color: LEDGER_CHART_PALETTE[idx % LEDGER_CHART_PALETTE.length],
          width: 2.5,
        },
        marker: { size: 6 },
      })),
      layout: { xaxis: { title: xKey }, yaxis: { title: yKeys.join(", ") } },
      note: "",
    };
  }

  return {
    data: yKeys.map((yk, idx) => ({
      type: "bar",
      name: yk,
      x: rows.map((r) => r[xKey]),
      y: rows.map((r) => toNumber(r[yk])),
      marker: {
        color: LEDGER_CHART_PALETTE[idx % LEDGER_CHART_PALETTE.length],
        line: { width: 0 },
      },
    })),
    layout: {
      barmode: yKeys.length > 1 ? "group" : "relative",
      xaxis: { title: xKey || "" },
      yaxis: { title: yKeys.join(", ") },
    },
    note: "",
  };
}
