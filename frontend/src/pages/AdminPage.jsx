import React, { useEffect, useState } from "react";
import {
  Activity,
  Check,
  Copy,
  KeyRound,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
  UserX,
  X,
} from "lucide-react";
import { apiRequest } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";

const TABS = [
  { id: "users", label: "Users & roles", icon: Users },
  { id: "resets", label: "Reset requests", icon: KeyRound },
  { id: "logs", label: "Activity & security logs", icon: Activity },
];

const ROLE_BADGE = {
  admin: "bg-ledger-50 text-ledger-700 border-ledger-200",
  user: "bg-shield-50 text-shield-400 border-shield-200",
  viewer: "bg-surface-muted text-muted border-line",
};

const ALERT_EVENTS = new Set([
  "query.blocked",
  "duckdb_explorer.blocked",
  "auth.login_failed",
  "auth.login_blocked_suspended",
]);

export default function AdminPage() {
  const { user: currentUser } = useAuth();
  const [tab, setTab] = useState("users");
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [resets, setResets] = useState([]);
  const [logs, setLogs] = useState([]);
  const [search, setSearch] = useState("");
  const [eventFilter, setEventFilter] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);

  // Create user modal/form toggle
  const [showCreate, setShowCreate] = useState(false);
  const [newUser, setNewUser] = useState({
    full_name: "",
    email: "",
    password: "",
    role: "user",
  });

  // One-time secret display banner (reset link or temp password)
  const [issuedSecret, setIssuedSecret] = useState(null);
  const [copied, setCopied] = useState(false);

  async function loadAll(q = search, ev = eventFilter) {
    setLoading(true);
    setError("");
    try {
      const [ov, uList, rList, lList] = await Promise.all([
        apiRequest("/admin/overview"),
        apiRequest(`/admin/users${q ? `?search=${encodeURIComponent(q)}` : ""}`),
        apiRequest("/admin/reset-requests"),
        apiRequest(
          `/admin/audit-logs?limit=150${ev ? `&event_type=${encodeURIComponent(ev)}` : ""}`
        ),
      ]);
      setOverview(ov);
      setUsers(uList);
      setResets(rList);
      setLogs(lList);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleCopy(text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore
    }
  }

  async function handleCreateUser(e) {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/admin/users", {
        method: "POST",
        body: { ...newUser, must_change_password: true },
      });
      setNotice(`Created user ${newUser.email}.`);
      setNewUser({ full_name: "", email: "", password: "", role: "user" });
      setShowCreate(false);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUpdateUser(userId, patch, msg) {
    setError("");
    try {
      await apiRequest(`/admin/users/${userId}`, {
        method: "PATCH",
        body: patch,
      });
      setNotice(msg);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteUser(u) {
    if (!window.confirm(`Permanently delete ${u.email} and all their workspaces?`)) return;
    setError("");
    try {
      await apiRequest(`/admin/users/${u.id}`, { method: "DELETE" });
      setNotice(`Deleted ${u.email}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleResetUser(u, mode) {
    setError("");
    try {
      const res = await apiRequest(`/admin/users/${u.id}/reset-password`, {
        method: "POST",
        body: { mode },
      });
      if (mode === "reset_token") {
        const fullUrl = `${window.location.origin}${res.reset_path}`;
        setIssuedSecret({
          title: `One-time reset link for ${res.user_email}`,
          detail: `Expires in ${res.expires_minutes} minutes. Copy and send this securely — it will not be shown again.`,
          value: fullUrl,
          token: res.token,
        });
      } else {
        setIssuedSecret({
          title: `Temporary password for ${res.user_email}`,
          detail: "User will be prompted to change this password right after signing in.",
          value: res.temp_password,
        });
      }
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleIssueForRequest(reqId) {
    setError("");
    try {
      const res = await apiRequest(`/admin/reset-requests/${reqId}/issue-token`, {
        method: "POST",
      });
      const fullUrl = `${window.location.origin}${res.reset_path}`;
      setIssuedSecret({
        title: `One-time reset link for ${res.user_email}`,
        detail: `Expires in ${res.expires_minutes} minutes. Share this link securely with the user.`,
        value: fullUrl,
        token: res.token,
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDismissRequest(reqId) {
    setError("");
    try {
      await apiRequest(`/admin/reset-requests/${reqId}/dismiss`, {
        method: "POST",
      });
      setNotice("Reset request dismissed.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  if (currentUser?.role !== "admin") {
    return (
      <div className="ledger-panel p-8 text-center space-y-2">
        <ShieldAlert className="w-8 h-8 text-risk-700 mx-auto" />
        <h1 className="text-lg font-semibold text-ink">Administrator access required</h1>
        <p className="text-sm text-muted">
          Sign in with an admin account to manage users, roles, password resets, and audit logs.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header className="ledger-panel relative overflow-hidden p-5 lg:p-6 flex flex-wrap items-center justify-between gap-4">
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-[3px]"
          style={{ background: "var(--hero-grad)" }}
        />
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-ledger-50 border border-ledger-200 text-ledger-700 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-display text-xl lg:text-2xl font-bold text-ink">
              Admin Control Center
            </h1>
            <p className="text-xs text-muted">
              Manage accounts, roles, access, password resets, and monitor all system activity.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => loadAll()}
          className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface hover:bg-surface-muted px-3 py-2 text-xs font-medium text-ink"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </header>

      {/* Summary KPI strip */}
      {overview && (
        <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: "Total users", value: overview.total_users, color: "bg-ledger-700" },
            { label: "Active", value: overview.active_users, color: "bg-shield-500" },
            { label: "Suspended", value: overview.suspended_users, color: "bg-risk-600" },
            { label: "Pending resets", value: overview.pending_reset_requests, color: "bg-signal-600" },
            { label: "Total queries", value: overview.total_queries, color: "bg-ledger-500" },
            { label: "Blocked SQL", value: overview.blocked_queries, color: "bg-risk-600" },
          ].map((item) => (
            <div key={item.label} className="ledger-panel relative overflow-hidden p-4">
              <div className={`absolute inset-x-0 top-0 h-[3px] ${item.color}`} />
              <p className="text-[11px] text-muted">{item.label}</p>
              <p className="font-display text-2xl font-bold text-ink tabular-nums mt-1">
                {item.value}
              </p>
            </div>
          ))}
        </section>
      )}

      {/* One-time secret banner */}
      {issuedSecret && (
        <div className="rounded-xl border border-shield-200 bg-shield-50 p-4 space-y-2.5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-ink">{issuedSecret.title}</p>
              <p className="text-xs text-muted mt-0.5">{issuedSecret.detail}</p>
            </div>
            <button
              onClick={() => setIssuedSecret(null)}
              className="text-muted hover:text-ink p-1"
              aria-label="Close"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <code className="flex-1 min-w-[200px] sql-block rounded-md px-3 py-2 text-xs font-mono break-all">
              {issuedSecret.value}
            </code>
            <button
              type="button"
              onClick={() => handleCopy(issuedSecret.value)}
              className="cyan-cta-btn inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-xs font-semibold shrink-0"
            >
              {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          {issuedSecret.token && (
            <p className="text-[11px] text-muted">
              Token only: <span className="font-mono text-ink">{issuedSecret.token}</span>
            </p>
          )}
        </div>
      )}

      {error && (
        <div className="rounded-md bg-risk-50 border border-risk-200 px-4 py-3 text-sm text-risk-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-md bg-ledger-50 border border-ledger-200 px-4 py-2.5 text-xs text-ink flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice("")} className="text-muted hover:text-ink">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-line">
        {TABS.map(({ id, label, icon: Icon }) => {
          const active = tab === id;
          const badge =
            id === "resets" && overview?.pending_reset_requests > 0
              ? overview.pending_reset_requests
              : null;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 -mb-px transition-colors ${
                active
                  ? "border-ledger-700 text-ledger-700"
                  : "border-transparent text-muted hover:text-ink"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
              {badge !== null && (
                <span className="rounded-full bg-signal-600 text-white text-[10px] px-1.5 py-0.5 leading-none">
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tab 1: Users & Roles */}
      {tab === "users" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadAll(search, eventFilter);
              }}
              className="flex items-center gap-2 flex-1 max-w-sm"
            >
              <div className="relative flex-1">
                <Search className="w-3.5 h-3.5 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name or email..."
                  className="ledger-input w-full pl-9 pr-3 py-2 text-xs"
                />
              </div>
              <button
                type="submit"
                className="rounded-md border border-line-strong bg-surface hover:bg-surface-muted px-3 py-2 text-xs font-medium text-ink"
              >
                Search
              </button>
            </form>
            <button
              type="button"
              onClick={() => setShowCreate((s) => !s)}
              className="cyan-cta-btn inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-xs font-semibold"
            >
              <Plus className="w-3.5 h-3.5" />
              Add user
            </button>
          </div>

          {showCreate && (
            <form
              onSubmit={handleCreateUser}
              className="ledger-panel p-4 grid grid-cols-1 md:grid-cols-5 gap-3 items-end"
            >
              <input
                type="text"
                required
                placeholder="Full name"
                value={newUser.full_name}
                onChange={(e) => setNewUser((p) => ({ ...p, full_name: e.target.value }))}
                className="ledger-input px-3 py-2 text-xs"
              />
              <input
                type="email"
                required
                placeholder="Email address"
                value={newUser.email}
                onChange={(e) => setNewUser((p) => ({ ...p, email: e.target.value }))}
                className="ledger-input px-3 py-2 text-xs"
              />
              <input
                type="password"
                required
                minLength={8}
                placeholder="Initial password (8+)"
                value={newUser.password}
                onChange={(e) => setNewUser((p) => ({ ...p, password: e.target.value }))}
                className="ledger-input px-3 py-2 text-xs"
              />
              <select
                value={newUser.role}
                onChange={(e) => setNewUser((p) => ({ ...p, role: e.target.value }))}
                className="ledger-input px-3 py-2 text-xs"
              >
                <option value="user">User</option>
                <option value="viewer">Viewer</option>
                <option value="admin">Admin</option>
              </select>
              <button
                type="submit"
                className="cyan-cta-btn rounded-md px-3 py-2 text-xs font-semibold"
              >
                Create account
              </button>
            </form>
          )}

          <div className="ledger-panel overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead>
                <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                  <th className="px-4 py-3 text-left">User</th>
                  <th className="px-4 py-3 text-left">Role</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-4 py-3 text-right">Usage</th>
                  <th className="px-4 py-3 text-right">Password recovery</th>
                  <th className="px-4 py-3 text-right">Access</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {users.map((u) => {
                  const isSelf = u.id === currentUser.id;
                  return (
                    <tr key={u.id} className="hover:bg-paper/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-ink">
                          {u.full_name || "Unnamed"}{" "}
                          {isSelf && <span className="text-[10px] text-ledger-700">(you)</span>}
                        </p>
                        <p className="text-muted text-[11px]">{u.email}</p>
                      </td>
                      <td className="px-4 py-3">
                        <select
                          disabled={isSelf}
                          value={u.role}
                          onChange={(e) =>
                            handleUpdateUser(u.id, { role: e.target.value }, `Updated role for ${u.email}.`)
                          }
                          className={`rounded border px-2 py-1 text-[11px] font-medium bg-surface ${
                            ROLE_BADGE[u.role] || ROLE_BADGE.user
                          } disabled:opacity-60`}
                        >
                          <option value="user">user</option>
                          <option value="viewer">viewer</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        {u.is_active ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-shield-50 border border-shield-200 px-2 py-0.5 text-[10px] font-medium text-shield-400">
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-risk-50 border border-risk-200 px-2 py-0.5 text-[10px] font-medium text-risk-700">
                            Suspended
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums text-muted whitespace-nowrap">
                        {u.dataset_count} data / {u.query_count} queries
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                        <button
                          type="button"
                          onClick={() => handleResetUser(u, "reset_token")}
                          className="rounded border border-ledger-200 bg-ledger-50 hover:bg-ledger-100 px-2 py-1 text-[11px] font-medium text-ledger-700"
                        >
                          Reset link
                        </button>
                        <button
                          type="button"
                          onClick={() => handleResetUser(u, "temp_password")}
                          className="rounded border border-line-strong bg-surface hover:bg-surface-muted px-2 py-1 text-[11px] font-medium text-ink"
                        >
                          Temp pass
                        </button>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        {!isSelf && (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              title={u.is_active ? "Suspend account" : "Reactivate account"}
                              onClick={() =>
                                handleUpdateUser(
                                  u.id,
                                  { is_active: !u.is_active },
                                  u.is_active ? `Suspended ${u.email}.` : `Reactivated ${u.email}.`
                                )
                              }
                              className="p-1.5 rounded border border-line hover:bg-surface-muted text-muted hover:text-ink"
                            >
                              {u.is_active ? (
                                <UserX className="w-3.5 h-3.5" />
                              ) : (
                                <UserCheck className="w-3.5 h-3.5 text-shield-400" />
                              )}
                            </button>
                            <button
                              type="button"
                              title="Delete user"
                              onClick={() => handleDeleteUser(u)}
                              className="p-1.5 rounded border border-line hover:border-risk-200 hover:bg-risk-50 text-muted hover:text-risk-700"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 2: Password Reset Requests */}
      {tab === "resets" && (
        <div className="ledger-panel overflow-x-auto">
          {resets.length === 0 ? (
            <p className="p-6 text-sm text-muted">No password reset requests yet.</p>
          ) : (
            <table className="min-w-full text-xs">
              <thead>
                <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                  <th className="px-4 py-3 text-left">User</th>
                  <th className="px-4 py-3 text-left">Note</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-4 py-3 text-left">Requested</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {resets.map((r) => (
                  <tr key={r.id} className="hover:bg-paper/60">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-ink">{r.full_name || "User"}</p>
                      <p className="text-[11px] text-muted">{r.email}</p>
                    </td>
                    <td className="px-4 py-3 text-muted max-w-xs">{r.note || "—"}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-medium border capitalize ${
                          r.status === "pending"
                            ? "bg-signal-50 text-signal-700 border-signal-200"
                            : r.status === "approved"
                            ? "bg-ledger-50 text-ledger-700 border-ledger-200"
                            : r.status === "used"
                            ? "bg-shield-50 text-shield-400 border-shield-200"
                            : "bg-surface-muted text-muted border-line"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-muted tabular-nums whitespace-nowrap">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap space-x-2">
                      {(r.status === "pending" || r.status === "expired") && (
                        <>
                          <button
                            type="button"
                            onClick={() => handleIssueForRequest(r.id)}
                            className="cyan-cta-btn rounded px-2.5 py-1 text-[11px] font-semibold"
                          >
                            Generate reset link
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDismissRequest(r.id)}
                            className="rounded border border-line-strong bg-surface hover:bg-surface-muted px-2.5 py-1 text-[11px] text-muted"
                          >
                            Dismiss
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Tab 3: Activity & Security Logs */}
      {tab === "logs" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={eventFilter}
              onChange={(e) => {
                setEventFilter(e.target.value);
                loadAll(search, e.target.value);
              }}
              className="ledger-input px-3 py-2 text-xs"
            >
              <option value="">All events</option>
              <option value="auth.login">auth.login</option>
              <option value="auth.login_failed">auth.login_failed</option>
              <option value="auth.register">auth.register</option>
              <option value="auth.password_reset_requested">auth.password_reset_requested</option>
              <option value="dataset.upload">dataset.upload</option>
              <option value="dataset.cleaning_apply">dataset.cleaning_apply</option>
              <option value="query.executed">query.executed</option>
              <option value="query.blocked">query.blocked</option>
              <option value="duckdb_explorer.blocked">duckdb_explorer.blocked</option>
              <option value="forecast.run">forecast.run</option>
            </select>
          </div>

          <div className="ledger-panel overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead>
                <tr className="border-b border-line bg-surface-muted/60 text-muted font-medium">
                  <th className="px-4 py-3 text-left">Time</th>
                  <th className="px-4 py-3 text-left">Event</th>
                  <th className="px-4 py-3 text-left">User</th>
                  <th className="px-4 py-3 text-left">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {logs.map((entry) => {
                  const isAlert = ALERT_EVENTS.has(entry.event_type);
                  return (
                    <tr key={entry.id} className="hover:bg-paper/60">
                      <td className="px-4 py-2.5 text-muted whitespace-nowrap">
                        {new Date(entry.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        <span
                          className={`inline-flex rounded px-2 py-0.5 font-mono text-[10px] border ${
                            isAlert
                              ? "bg-risk-50 text-risk-700 border-risk-200"
                              : "bg-surface-muted text-ink border-line"
                          }`}
                        >
                          {entry.event_type}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-ink whitespace-nowrap">
                        {entry.user_email || "anonymous"}
                      </td>
                      <td className="px-4 py-2.5 text-muted max-w-md truncate font-mono text-[11px]">
                        {JSON.stringify(entry.event_details_json)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
