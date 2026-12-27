import React, { useEffect, useState } from "react";
import { Check, Save } from "lucide-react";
import { apiRequest } from "../../api/client.js";
import DuckDbExplorerTab from "../duckdb/DuckDbExplorerTab.jsx";

const DATA_TYPES = ["integer", "float", "boolean", "date", "datetime", "categorical", "text"];
const ROLES = [
  "identifier",
  "date",
  "product",
  "category",
  "quantity",
  "unit_price",
  "revenue",
  "customer",
  "region",
  "stock_quantity",
  "other",
];

export default function SchemaProfileTab({ dataset, onDatasetUpdated }) {
  const [preview, setPreview] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const initial = {};
    for (const col of dataset.columns || []) {
      initial[col.column_name] = {
        confirmed_type: col.confirmed_type || col.inferred_type,
        semantic_role: col.semantic_role || "other",
        description: col.description || "",
      };
    }
    setDrafts(initial);
  }, [dataset]);

  useEffect(() => {
    apiRequest(`/datasets/${dataset.id}/preview?limit=15&offset=0`)
      .then(setPreview)
      .catch((err) => setError(err.message));
  }, [dataset.id, dataset.active_version_id]);

  function updateField(colName, key, value) {
    setDrafts((prev) => ({
      ...prev,
      [colName]: { ...prev[colName], [key]: value },
    }));
  }

  async function handleConfirmAll() {
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const payload = {
        columns: Object.entries(drafts).map(([column_name, d]) => ({
          column_name,
          confirmed_type: d.confirmed_type,
          semantic_role: d.semantic_role,
          description: d.description,
        })),
      };
      const updated = await apiRequest(`/datasets/${dataset.id}/confirm-schema`, {
        method: "POST",
        body: payload,
      });
      onDatasetUpdated(updated);
      setMessage("Schema saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-8">
      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-md bg-ledger-50 border border-ledger-200 px-4 py-3 text-sm text-ledger-800 flex items-center gap-2">
          <Check className="w-4 h-4 text-ledger-600" />
          {message}
        </div>
      )}

      <section className="ledger-panel overflow-hidden">
        <div className="px-5 py-4 border-b border-line flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-xl">
            <h2 className="text-base font-semibold text-ink">
              Column profile and business meanings
            </h2>
            <p className="text-sm text-muted mt-0.5">
              Confirm what each column represents so questions and forecasts use the right fields.
            </p>
          </div>
          <button
            onClick={handleConfirmAll}
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 text-white text-sm font-medium px-4 py-2 transition-colors shrink-0"
          >
            <Save className="w-4 h-4" />
            {saving ? "Saving..." : "Save schema"}
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-surface-muted/60 text-xs font-medium text-muted">
                <th className="px-5 py-3 text-left">Column</th>
                <th className="px-4 py-3 text-left">Summary</th>
                <th className="px-4 py-3 text-left">Data type</th>
                <th className="px-4 py-3 text-left">Role</th>
                <th className="px-4 py-3 text-left">Meaning</th>
                <th className="px-5 py-3 text-left">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {(dataset.columns || []).map((col) => {
                const draft = drafts[col.column_name] || {};
                const stats = col.profile_json || {};
                return (
                  <tr key={col.id} className="hover:bg-paper/60">
                    <td className="px-5 py-3.5 align-top">
                      <p className="font-semibold text-ink">{col.column_name}</p>
                      <p className="text-xs text-muted mt-0.5">
                        Detected as {col.inferred_type}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 align-top text-xs text-muted space-y-0.5 tabular-nums whitespace-nowrap">
                      <p>
                        {stats.null_count ?? 0} blank ({stats.null_pct ?? 0}%)
                      </p>
                      <p>{stats.unique_count ?? 0} unique values</p>
                      {stats.min !== undefined && (
                        <p>
                          Range {String(stats.min)} to {String(stats.max)}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <select
                        value={draft.confirmed_type || col.inferred_type}
                        onChange={(e) =>
                          updateField(col.column_name, "confirmed_type", e.target.value)
                        }
                        className="ledger-input px-2.5 py-1.5 text-xs"
                      >
                        {DATA_TYPES.map((t) => (
                          <option key={t} value={t}>
                            {t}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <select
                        value={draft.semantic_role || col.semantic_role}
                        onChange={(e) =>
                          updateField(col.column_name, "semantic_role", e.target.value)
                        }
                        className="ledger-input px-2.5 py-1.5 text-xs"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {r.replace("_", " ")}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <input
                        type="text"
                        value={draft.description ?? ""}
                        onChange={(e) =>
                          updateField(col.column_name, "description", e.target.value)
                        }
                        className="ledger-input w-64 px-2.5 py-1.5 text-xs"
                      />
                    </td>
                    <td className="px-5 py-3.5 align-top whitespace-nowrap">
                      {col.is_confirmed ? (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-ledger-50 text-ledger-700 border border-ledger-200">
                          Confirmed
                        </span>
                      ) : (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-signal-50 text-signal-700 border border-signal-200">
                          Suggested
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="ledger-panel overflow-hidden">
        <div className="px-5 py-3.5 border-b border-line">
          <h3 className="text-sm font-semibold text-ink tabular-nums">
            Sample rows ({preview?.rows?.length || 0} of {preview?.total_rows ?? dataset.row_count})
          </h3>
        </div>
        <div className="overflow-x-auto">
          {preview && preview.rows.length > 0 ? (
            <table className="min-w-full text-xs">
              <thead>
                <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                  {preview.columns.map((c) => (
                    <th key={c} className="px-4 py-2.5 text-left whitespace-nowrap">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {preview.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-paper/60">
                    {preview.columns.map((c) => (
                      <td key={c} className="px-4 py-2.5 whitespace-nowrap text-ink">
                        {row[c] === null || row[c] === undefined ? (
                          <span className="text-muted/60 italic">blank</span>
                        ) : (
                          String(row[c])
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="p-5 text-sm text-muted">Loading rows...</p>
          )}
        </div>
      </section>

      <DuckDbExplorerTab dataset={dataset} />
    </div>
  );
}
