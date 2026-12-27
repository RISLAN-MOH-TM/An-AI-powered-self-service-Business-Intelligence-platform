import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FolderOpen, Plus, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client.js";

export default function WorkspacesPage() {
  const [workspaces, setWorkspaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);

  async function loadWorkspaces() {
    setLoading(true);
    setError("");
    try {
      const rows = await apiRequest("/workspaces");
      setWorkspaces(rows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadWorkspaces();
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

  return (
    <div className="space-y-8">
      <div className="max-w-2xl">
        <h1 className="text-[28px] font-bold tracking-tight text-ink">
          Workspaces
        </h1>
        <p className="text-sm text-muted mt-1.5 leading-relaxed">
          Keep each business area in its own space so datasets, cleaning history, questions, and forecasts stay organized.
        </p>
      </div>

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}

      <form
        onSubmit={handleCreate}
        className="ledger-panel p-5 space-y-3"
      >
        <p className="text-sm font-medium text-ink">New workspace</p>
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
        <div className="ledger-panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-surface-muted/60 text-xs font-medium text-muted">
                <th className="px-5 py-3 text-left">Workspace</th>
                <th className="px-5 py-3 text-left hidden md:table-cell">Notes</th>
                <th className="px-5 py-3 text-right">Datasets</th>
                <th className="px-5 py-3 text-right hidden sm:table-cell">Created</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {workspaces.map((ws) => (
                <tr key={ws.id} className="hover:bg-paper/70 transition-colors">
                  <td className="px-5 py-4">
                    <Link
                      to={`/workspaces/${ws.id}`}
                      className="font-semibold text-ink hover:text-ledger-700"
                    >
                      {ws.name}
                    </Link>
                    <p className="text-xs text-muted mt-0.5 md:hidden">
                      {ws.description || "No description"}
                    </p>
                  </td>
                  <td className="px-5 py-4 text-muted hidden md:table-cell max-w-md truncate">
                    {ws.description || "—"}
                  </td>
                  <td className="px-5 py-4 text-right tabular-nums text-ink">
                    {ws.dataset_count}
                  </td>
                  <td className="px-5 py-4 text-right tabular-nums text-muted hidden sm:table-cell">
                    {new Date(ws.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-5 py-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-3">
                      <Link
                        to={`/workspaces/${ws.id}`}
                        className="text-sm font-medium text-ledger-700 hover:text-ledger-600 underline underline-offset-2"
                      >
                        Open
                      </Link>
                      <button
                        onClick={() => handleDelete(ws.id)}
                        className="text-muted hover:text-risk-600 p-1 rounded-md transition-colors"
                        title="Delete workspace"
                        aria-label={`Delete ${ws.name}`}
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
