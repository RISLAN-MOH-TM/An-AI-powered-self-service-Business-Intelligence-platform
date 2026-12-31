import React, { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  Trash2,
  Upload,
  X,
} from "lucide-react";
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

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function WorkspaceDatasetsPage() {
  const { workspaceId } = useParams();
  const fileInputRef = useRef(null);
  const [workspace, setWorkspace] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadResults, setUploadResults] = useState([]);
  const [customName, setCustomName] = useState("");
  const [sheetName, setSheetName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);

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

  function addFiles(fileList) {
    const incoming = Array.from(fileList || []);
    if (!incoming.length) return;
    setSelectedFiles((prev) => {
      const existingKeys = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const unique = incoming.filter((f) => !existingKeys.has(`${f.name}:${f.size}`));
      return [...prev, ...unique];
    });
    setUploadResults([]);
    setError("");
  }

  function removeSelectedFile(idx) {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== idx));
  }

  async function handleUpload(e) {
    e.preventDefault();
    if (selectedFiles.length === 0 || uploading) return;
    setUploading(true);
    setError("");

    const initialStatus = selectedFiles.map((f) => ({
      name: f.name,
      status: "pending",
      message: "Waiting...",
    }));
    setUploadResults(initialStatus);

    const isSingle = selectedFiles.length === 1;
    const failedFiles = [];

    for (let i = 0; i < selectedFiles.length; i += 1) {
      const f = selectedFiles[i];
      setUploadResults((prev) =>
        prev.map((item, idx) =>
          idx === i ? { ...item, status: "uploading", message: "Uploading & profiling..." } : item
        )
      );
      try {
        const formData = new FormData();
        formData.append("file", f);
        if (isSingle && customName.trim()) formData.append("name", customName.trim());
        if (sheetName.trim()) formData.append("sheet_name", sheetName.trim());

        const created = await apiRequest(
          `/workspaces/${workspaceId}/datasets/upload`,
          { method: "POST", body: formData }
        );
        setDatasets((prev) => [created, ...prev]);
        setUploadResults((prev) =>
          prev.map((item, idx) =>
            idx === i
              ? {
                  ...item,
                  status: "done",
                  message: `${created.row_count.toLocaleString()} rows × ${created.column_count} cols`,
                }
              : item
          )
        );
      } catch (err) {
        failedFiles.push(f);
        setUploadResults((prev) =>
          prev.map((item, idx) =>
            idx === i
              ? { ...item, status: "error", message: err.message || "Upload failed" }
              : item
          )
        );
      }
    }

    setSelectedFiles(failedFiles);
    if (failedFiles.length === 0) {
      setCustomName("");
      setSheetName("");
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
    setUploading(false);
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
            "Upload one or more CSV, Excel (.xlsx), JSON, or structured text (.txt/.tsv) files to profile columns, check quality, ask questions, and forecast sales."}
        </p>
      </div>

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}

      <form onSubmit={handleUpload} className="ledger-panel p-5 space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-medium text-ink">
            Upload datasets (single or multiple files)
          </p>
          <p className="text-xs text-muted">
            Original files are preserved unchanged; cleaning runs on a copy.
          </p>
        </div>

        {/* Drag-and-drop multi-file picker */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            addFiles(e.dataTransfer.files);
          }}
          className={`rounded-lg border-2 border-dashed px-4 py-5 text-center transition-colors ${
            dragging
              ? "border-ledger-500 bg-ledger-50/70"
              : "border-line-strong bg-paper/40 hover:border-ledger-300"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".csv,.xlsx,.json,.txt,.tsv"
            onChange={(e) => addFiles(e.target.files)}
            className="hidden"
            id="multi-file-upload"
          />
          <label
            htmlFor="multi-file-upload"
            className="cursor-pointer inline-flex flex-col items-center gap-1.5"
          >
            <Upload className="w-5 h-5 text-ledger-700" />
            <span className="text-sm font-medium text-ink">
              Click to select files or drag & drop here
            </span>
            <span className="text-xs text-muted">
              Supports multiple .csv, .xlsx, .json, .txt, .tsv files (up to 50 MB each)
            </span>
          </label>
        </div>

        {/* Selected files queue */}
        {selectedFiles.length > 0 && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-muted">
              <span>{selectedFiles.length} file(s) ready to upload</span>
              <button
                type="button"
                disabled={uploading}
                onClick={() => {
                  setSelectedFiles([]);
                  if (fileInputRef.current) fileInputRef.current.value = "";
                }}
                className="text-muted hover:text-ink underline"
              >
                Clear all
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {selectedFiles.map((f, idx) => (
                <span
                  key={`${f.name}-${f.size}-${idx}`}
                  className="inline-flex items-center gap-2 rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs text-ink"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5 text-ledger-700 shrink-0" />
                  <span className="max-w-[200px] truncate font-medium">{f.name}</span>
                  <span className="text-muted tabular-nums">{formatBytes(f.size)}</span>
                  <button
                    type="button"
                    disabled={uploading}
                    onClick={() => removeSelectedFile(idx)}
                    aria-label={`Remove ${f.name}`}
                    className="text-muted hover:text-risk-600"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </span>
              ))}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-[1fr_1fr_auto] gap-3 items-center">
          <input
            type="text"
            value={customName}
            disabled={selectedFiles.length > 1}
            onChange={(e) => setCustomName(e.target.value)}
            placeholder={
              selectedFiles.length > 1
                ? "Auto-named from filenames (multi-file mode)"
                : "Dataset name (optional)"
            }
            className="ledger-input px-3 py-2 text-sm disabled:opacity-60"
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
            disabled={uploading || selectedFiles.length === 0}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-ledger-600 hover:bg-ledger-500 disabled:opacity-60 text-white font-medium px-4 py-2 text-sm transition-colors"
          >
            <Upload className="w-4 h-4" />
            {uploading
              ? "Uploading..."
              : selectedFiles.length > 1
              ? `Upload ${selectedFiles.length} files`
              : "Upload file"}
          </button>
        </div>

        {/* Per-file upload progress / result summary */}
        {uploadResults.length > 0 && (
          <div className="rounded-md border border-line bg-paper/50 divide-y divide-line text-xs">
            {uploadResults.map((res, idx) => (
              <div
                key={`${res.name}-${idx}`}
                className="px-3.5 py-2 flex items-center justify-between gap-3"
              >
                <span className="font-medium text-ink truncate">{res.name}</span>
                <span
                  className={`inline-flex items-center gap-1.5 shrink-0 ${
                    res.status === "done"
                      ? "text-shield-400"
                      : res.status === "error"
                      ? "text-risk-700"
                      : "text-muted"
                  }`}
                >
                  {res.status === "uploading" && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  {res.status === "done" && <CheckCircle2 className="w-3.5 h-3.5" />}
                  {res.status === "error" && <AlertCircle className="w-3.5 h-3.5" />}
                  {res.message}
                </span>
              </div>
            ))}
          </div>
        )}
      </form>

      {loading ? (
        <p className="text-sm text-muted">Loading datasets...</p>
      ) : datasets.length === 0 ? (
        <div className="border border-dashed border-line-strong rounded-lg px-6 py-12 text-center">
          <FileSpreadsheet className="w-8 h-8 text-muted mx-auto mb-2.5" />
          <p className="text-sm text-ink font-medium">No datasets uploaded yet</p>
          <p className="text-sm text-muted mt-1">
            Pick one or more CSV, Excel, JSON, or TXT files above to begin profiling.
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
