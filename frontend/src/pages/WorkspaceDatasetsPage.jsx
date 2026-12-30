import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FileSpreadsheet, Trash2, Upload } from "lucide-react";
import { apiRequest } from "../api/client.js";

const STATUS_STYLE = {
  uploaded: "bg-surface-muted text-muted border-line",
  profiled: "bg-ledger-50 text-ledger-700 border-ledger-200",
  schema_confirmed: "bg-ledger-50 text-ledger-700 border-ledger-200",
  cleaned: "bg-ledger-100/70 text-ledger-800 border-ledger-200",
};

const STATUS_LABEL = {
  uploaded: "Uploaded",
  profiled: "Profiled",
  schema_confirmed: "Schema confirmed",
  cleaned: "Cleaned",
};

export default function WorkspaceDatasetsPage() {
  const { workspaceId } = useParams();
  const [workspace, setWorkspace] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [file, setFile] = useState(null);
  const [customName, setCustomName] = useState("");
  const [sheetName, setSheetName] = useState("");
  const [uploading, setUploading] = useState(false);

  async function loadAll() {
    setLoading(true);
    setError("");
    try {
      const [ws, list] = await Promise.all([
        apiRequest(`/workspaces/${workspaceId}`),
        apiRequest(`/workspaces/${workspaceId}/datasets`),
      ]);
      setWorkspace(ws);
      setDatasets(list);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [workspaceId]);

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      if (customName.trim()) formData.append("name", customName.trim());
      if (sheetName.trim()) formData.append("sheet_name", sheetName.trim());

      const created = await apiRequest(
        `/workspaces/${workspaceId}/datasets/upload`,
        { method: "POST", body: formData }
      );
      setDatasets((prev) => [created, ...prev]);
      setFile(null);
      setCustomName("");
      setSheetName("");
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(id) {
    if (!window.confirm("Delete this dataset and its saved versions?")) return;
    try {
      await apiRequest(`/datasets/${id}`, { method: "DELETE" });
      setDatasets((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <Link
          to="/workspaces"
          className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ledger-700"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          All workspaces
        </Link>
        <h1 className="text-[28px] font-bold tracking-tight text-ink">
          {workspace?.name || "Workspace"}
        </h1>
        <p className="text-sm text-muted max-w-2xl leading-relaxed">
          {workspace?.description ||
            "Upload a CSV, Excel workbook (.xlsx), or flat JSON file to profile columns, check quality, ask questions, and forecast sales."}
        </p>
      </div>

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}

      <form onSubmit={handleUpload} className="ledger-panel p-5 space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-medium text-ink">Upload spreadsheet</p>
          <p className="text-xs text-muted">
            Original files are preserved unchanged; cleaning runs on a copy.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-[1.4fr_1fr_0.9fr_auto] gap-3 items-center">
          <input
            type="file"
            accept=".csv,.xlsx,.json,.txt,.tsv"
            required
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-sm text-muted file:mr-3 file:py-2 file:px-3 file:rounded-md file:border file:border-line-strong file:text-xs file:font-medium file:bg-surface file:text-ink hover:file:bg-surface-muted"
          />
          <input
            type="text"
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            placeholder="Dataset name (optional)"
            className="ledger-input px-3 py-2 text-sm"
          />
          <input
            type="text"
            value={sheetName}
            onChange={(e) => setSheetName(e.target.value)}
            placeholder="Excel sheet (optional)"
            className="ledger-input px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={uploading || !file}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 text-white font-medium px-4 py-2 text-sm transition-colors"
          >
            <Upload className="w-4 h-4" />
            {uploading ? "Uploading..." : "Upload file"}
          </button>
        </div>
      </form>

      {loading ? (
        <p className="text-sm text-muted">Loading datasets...</p>
      ) : datasets.length === 0 ? (
        <div className="border border-dashed border-line-strong rounded-lg px-6 py-12 text-center">
          <FileSpreadsheet className="w-8 h-8 text-muted mx-auto mb-2.5" />
          <p className="text-sm text-ink font-medium">No datasets uploaded yet</p>
          <p className="text-sm text-muted mt-1">
            Pick a CSV, Excel, or JSON file above to begin profiling.
          </p>
        </div>
      ) : (
        <div className="ledger-panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-surface-muted/60 text-xs font-medium text-muted">
                <th className="px-5 py-3 text-left">Dataset</th>
                <th className="px-5 py-3 text-left hidden sm:table-cell">Format</th>
                <th className="px-5 py-3 text-right">Rows</th>
                <th className="px-5 py-3 text-right hidden md:table-cell">Columns</th>
                <th className="px-5 py-3 text-left">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {datasets.map((ds) => (
                <tr key={ds.id} className="hover:bg-paper/70 transition-colors">
                  <td className="px-5 py-4">
                    <Link
                      to={`/datasets/${ds.id}`}
                      className="font-semibold text-ink hover:text-ledger-700"
                    >
                      {ds.name}
                    </Link>
                    <p className="text-xs text-muted mt-0.5 truncate max-w-xs">
                      {ds.original_filename}
                    </p>
                  </td>
                  <td className="px-5 py-4 text-muted uppercase text-xs font-medium hidden sm:table-cell">
                    {ds.file_type}
                  </td>
                  <td className="px-5 py-4 text-right tabular-nums text-ink">
                    {ds.row_count.toLocaleString()}
                  </td>
                  <td className="px-5 py-4 text-right tabular-nums text-muted hidden md:table-cell">
                    {ds.column_count}
                  </td>
                  <td className="px-5 py-4">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
                        STATUS_STYLE[ds.status] || STATUS_STYLE.uploaded
                      }`}
                    >
                      {STATUS_LABEL[ds.status] || ds.status}
                    </span>
                  </td>
                  <td className="px-5 py-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-3">
                      <Link
                        to={`/datasets/${ds.id}`}
                        className="text-sm font-medium text-ledger-700 hover:text-ledger-600 underline underline-offset-2"
                      >
                        Open studio
                      </Link>
                      <button
                        onClick={() => handleDelete(ds.id)}
                        className="text-muted hover:text-risk-600 p-1 rounded-md transition-colors"
                        title="Delete dataset"
                        aria-label={`Delete ${ds.name}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
