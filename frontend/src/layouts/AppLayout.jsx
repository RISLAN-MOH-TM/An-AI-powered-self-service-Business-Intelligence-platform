import React, { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  FolderKanban,
  KeyRound,
  LogOut,
  Menu,
  ShieldCheck,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { apiRequest } from "../api/client.js";
import { LedgerMark } from "../components/AuthExperience.jsx";
import ThemeToggle from "../components/ThemeToggle.jsx";

export { LedgerMark };

export default function AppLayout() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  // Always start collapsed (hidden to icon rail) on sign-in / load; click › arrow to expand
  const [collapsed, setCollapsed] = useState(true);
  const [showPwModal, setShowPwModal] = useState(false);
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [pwMsg, setPwMsg] = useState("");
  const [pwErr, setPwErr] = useState("");

  async function handlePasswordChange(e) {
    e.preventDefault();
    setPwErr("");
    setPwMsg("");
    try {
      await apiRequest("/auth/change-password", {
        method: "POST",
        body: { current_password: curPw, new_password: newPw },
      });
      setPwMsg("Password updated successfully.");
      setCurPw("");
      setNewPw("");
      window.setTimeout(() => {
        setShowPwModal(false);
        window.location.reload();
      }, 900);
    } catch (err) {
      setPwErr(err.message);
    }
  }

  const railContent = (isCompact = false) => (
    <div className="flex flex-col h-full">
      <div
        className={`h-16 flex items-center border-b border-line ${
          isCompact ? "justify-center px-2" : "justify-between px-4"
        }`}
      >
        <Link
          to="/workspaces"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5 min-w-0"
          title="Self-Service BI"
        >
          <LedgerMark size={28} />
          {!isCompact && (
            <span className="font-display font-bold text-[15px] tracking-tight text-ink truncate">
              Self-Service BI
            </span>
          )}
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-md text-muted hover:text-ink hover:bg-surface-muted"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className={`flex-1 py-4 space-y-1 ${isCompact ? "px-2" : "px-3"}`}>
        <NavLink
          to="/workspaces"
          title="Workspaces"
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            `relative flex items-center rounded-lg text-sm font-medium transition-colors ${
              isCompact ? "justify-center p-2.5" : "gap-2.5 px-3 py-2"
            } ${
              isActive
                ? "bg-ledger-50 text-ledger-700 border border-ledger-200/70"
                : "text-muted hover:bg-surface-muted hover:text-ink border border-transparent"
            }`
          }
        >
          {({ isActive }) => (
            <>
              {isActive && !isCompact && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-ledger-700 shadow-[0_0_8px_rgba(34,211,238,0.6)]" />
              )}
              <FolderKanban className="w-4 h-4 shrink-0" />
              {!isCompact && <span>Workspaces</span>}
            </>
          )}
        </NavLink>

        {user?.role === "admin" && (
          <NavLink
            to="/admin"
            title="Admin Control Center"
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `relative flex items-center rounded-lg text-sm font-medium transition-colors ${
                isCompact ? "justify-center p-2.5" : "gap-2.5 px-3 py-2"
              } ${
                isActive
                  ? "bg-ledger-50 text-ledger-700 border border-ledger-200/70"
                  : "text-muted hover:bg-surface-muted hover:text-ink border border-transparent"
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && !isCompact && (
                  <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-ledger-700 shadow-[0_0_8px_rgba(34,211,238,0.6)]" />
                )}
                <ShieldCheck className="w-4 h-4 shrink-0" />
                {!isCompact && <span>Admin</span>}
              </>
            )}
          </NavLink>
        )}
      </nav>

      <div
        className={`border-t border-line ${
          isCompact ? "px-2 py-3 space-y-3 flex flex-col items-center" : "px-4 py-4 space-y-3"
        }`}
      >
        {isCompact ? (
          <ThemeToggle compact />
        ) : (
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted font-medium">Theme</span>
            <ThemeToggle compact={false} />
          </div>
        )}

        {!isCompact && (
          <div className="flex items-start gap-2 rounded-lg border border-shield-200 bg-shield-50 p-2.5 text-[11px] text-muted leading-relaxed">
            <ShieldCheck className="w-4 h-4 text-shield-400 shrink-0 mt-0.5" />
            <p>SQLGlot validates every query before read-only DuckDB execution.</p>
          </div>
        )}

        <div
          className={`pt-3 border-t border-line w-full flex items-center ${
            isCompact ? "justify-center" : "justify-between gap-2"
          }`}
        >
          {!isCompact && (
            <div className="min-w-0">
              <p className="text-sm font-medium text-ink truncate">
                {user?.full_name || "Account"}
              </p>
              <p className="text-xs text-muted truncate">{user?.email}</p>
            </div>
          )}
          <button
            onClick={logout}
            className="p-2 rounded-md text-muted hover:text-ink hover:bg-surface-muted transition-colors shrink-0"
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-paper text-ink relative">
      <div className="pointer-events-none fixed inset-0 cyber-grid-bg opacity-60" />
      <div
        className="pointer-events-none fixed -top-32 right-0 w-[460px] h-[460px] rounded-full blur-[130px]"
        style={{ backgroundColor: "var(--glow-orb-1)" }}
      />

      {/* Desktop collapsible sidebar */}
      <aside
        className={`hidden lg:block shrink-0 bg-surface/90 backdrop-blur-md border-r border-line sticky top-0 h-screen z-20 transition-all duration-200 ${
          collapsed ? "w-[64px]" : "w-[228px]"
        }`}
      >
        {railContent(collapsed)}

        {/* Edge arrow toggle button */}
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="absolute -right-3 top-[22px] w-6 h-6 rounded-full border border-line-strong bg-surface text-muted hover:text-ledger-700 hover:border-ledger-200 flex items-center justify-center shadow-sm transition-colors z-30"
        >
          {collapsed ? (
            <ChevronRight className="w-3.5 h-3.5" />
          ) : (
            <ChevronLeft className="w-3.5 h-3.5" />
          )}
        </button>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-64 max-w-[80vw] bg-surface border-r border-line h-full">
            {railContent(false)}
          </aside>
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col relative z-10">
        <header className="lg:hidden h-14 px-4 bg-surface/90 backdrop-blur-md border-b border-line flex items-center justify-between sticky top-0 z-20">
          <Link to="/workspaces" className="flex items-center gap-2">
            <LedgerMark size={26} />
            <span className="font-display font-bold text-sm tracking-tight text-ink">
              Self-Service BI
            </span>
          </Link>
          <button
            onClick={() => setMobileOpen(true)}
            className="p-2 rounded-md text-muted hover:text-ink hover:bg-surface-muted"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
        </header>

        <main className="flex-1">
          <div className="max-w-[1600px] mx-auto px-4 py-5 lg:px-7 lg:py-6 space-y-4">
            {user?.must_change_password && (
              <div className="rounded-lg border border-signal-200 bg-signal-50 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs text-ink">
                <span className="inline-flex items-center gap-2 font-medium">
                  <KeyRound className="w-4 h-4 text-signal-600 shrink-0" />
                  An administrator set a temporary password. Please change it to keep your account secure.
                </span>
                <button
                  type="button"
                  onClick={() => setShowPwModal(true)}
                  className="rounded-md bg-signal-600 text-white px-3 py-1.5 font-semibold hover:opacity-90"
                >
                  Change password
                </button>
              </div>
            )}
            <Outlet />
          </div>
        </main>
      </div>

      {showPwModal && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <form onSubmit={handlePasswordChange} className="glass-auth-card w-full max-w-sm p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-bold text-ink">Change password</h2>
              <button type="button" onClick={() => setShowPwModal(false)} className="text-muted hover:text-ink">
                <X className="w-4 h-4" />
              </button>
            </div>
            {pwErr && <p className="rounded bg-risk-50 border border-risk-200 p-2 text-xs text-risk-700">{pwErr}</p>}
            {pwMsg && <p className="rounded bg-shield-50 border border-shield-200 p-2 text-xs text-shield-400">{pwMsg}</p>}
            <input
              type="password"
              required
              placeholder="Current / temporary password"
              value={curPw}
              onChange={(e) => setCurPw(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="New password (8+ characters)"
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              className="ledger-input w-full px-3 py-2 text-sm"
            />
            <button type="submit" className="cyan-cta-btn w-full rounded-lg py-2 text-sm font-semibold">
              Update password
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
