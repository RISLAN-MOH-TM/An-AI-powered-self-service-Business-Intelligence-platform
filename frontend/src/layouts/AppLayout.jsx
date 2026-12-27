import React, { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { FolderKanban, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { LedgerMark } from "../components/AuthExperience.jsx";
import ThemeToggle from "../components/ThemeToggle.jsx";

export { LedgerMark };

export default function AppLayout() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const railContent = (
    <div className="flex flex-col h-full">
      <div className="px-5 h-16 flex items-center justify-between border-b border-line">
        <Link
          to="/workspaces"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5"
        >
          <LedgerMark size={28} />
          <span className="font-display font-bold text-[15px] tracking-tight text-ink">
            Self-Service BI
          </span>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-md text-muted hover:text-ink hover:bg-surface-muted"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-5 space-y-1">
        <NavLink
          to="/workspaces"
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            `relative flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
              isActive
                ? "bg-ledger-50 text-ledger-700 border border-ledger-200/70"
                : "text-muted hover:bg-surface-muted hover:text-ink border border-transparent"
            }`
          }
        >
          {({ isActive }) => (
            <>
              {isActive && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-ledger-700 shadow-[0_0_8px_rgba(34,211,238,0.6)]" />
              )}
              <FolderKanban className="w-4 h-4" />
              Workspaces
            </>
          )}
        </NavLink>
      </nav>

      <div className="px-4 py-4 border-t border-line space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted font-medium">Theme</span>
          <ThemeToggle compact={false} />
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-shield-200 bg-shield-50 p-2.5 text-[11px] text-muted leading-relaxed">
          <ShieldCheck className="w-4 h-4 text-shield-400 shrink-0 mt-0.5" />
          <p>
            SQLGlot validates every query before read-only DuckDB execution.
          </p>
        </div>

        <div className="pt-3 border-t border-line flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-sm font-medium text-ink truncate">
              {user?.full_name || "Account"}
            </p>
            <p className="text-xs text-muted truncate">{user?.email}</p>
          </div>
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
      {/* Subtle ambient glow behind workspace */}
      <div className="pointer-events-none fixed inset-0 cyber-grid-bg opacity-60" />
      <div
        className="pointer-events-none fixed -top-32 right-0 w-[460px] h-[460px] rounded-full blur-[130px]"
        style={{ backgroundColor: "var(--glow-orb-1)" }}
      />

      {/* Desktop rail */}
      <aside className="hidden lg:block w-[240px] shrink-0 bg-surface/90 backdrop-blur-md border-r border-line sticky top-0 h-screen z-10">
        {railContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-64 max-w-[80vw] bg-surface border-r border-line h-full">
            {railContent}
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
          <div className="max-w-[1200px] mx-auto px-5 py-7 lg:px-10 lg:py-9">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
