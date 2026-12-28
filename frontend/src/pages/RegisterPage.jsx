import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, Lock, Mail, ShieldCheck, User } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import AuthExperience from "../components/AuthExperience.jsx";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(fullName, email, password);
      navigate("/workspaces");
    } catch (err) {
      if (err.status >= 500) {
        setError(
          "Server could not create your account (500). Make sure PostgreSQL is running (docker compose up -d postgres) and check /api/v1/health."
        );
      } else {
        setError(err.message);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthExperience>
      <div className="auth-toggle-track grid grid-cols-2 p-1 rounded-lg mb-6 text-xs font-medium">
        <Link
          to="/login"
          className="text-center py-2 rounded-md text-muted hover:text-ink transition-colors"
        >
          Sign in
        </Link>
        <div className="text-center py-2 rounded-md bg-surface text-ledger-700 border border-line-strong font-semibold">
          Create account
        </div>
      </div>

      <div className="mb-6">
        <h2 className="font-display text-2xl font-bold tracking-tight text-ink">
          Create workspace account
        </h2>
        <p className="text-sm text-muted mt-1">
          Start profiling, cleaning, and querying your data privately.
        </p>
      </div>

      {error && (
        <div className="mb-5 rounded-lg bg-risk-50 border border-risk-200 px-3.5 py-2.5 text-xs text-risk-700 leading-relaxed">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="reg-name"
            className="block text-xs font-semibold text-ink mb-1.5"
          >
            Full name
          </label>
          <div className="relative">
            <User className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              id="reg-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="ledger-input w-full pl-10 pr-3.5 py-2.5 text-sm"
              placeholder="Rislan Mohamed"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="reg-email"
            className="block text-xs font-semibold text-ink mb-1.5"
          >
            Email address
          </label>
          <div className="relative">
            <Mail className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              id="reg-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="ledger-input w-full pl-10 pr-3.5 py-2.5 text-sm"
              placeholder="you@company.com"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="reg-password"
            className="block text-xs font-semibold text-ink mb-1.5"
          >
            Password
          </label>
          <div className="relative">
            <Lock className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              id="reg-password"
              type={showPassword ? "text" : "password"}
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="ledger-input w-full pl-10 pr-10 py-2.5 text-sm"
              placeholder="At least 8 characters"
            />
            <button
              type="button"
              onClick={() => setShowPassword((s) => !s)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink transition-colors"
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="cyan-cta-btn w-full rounded-lg font-semibold py-2.5 px-4 text-sm inline-flex items-center justify-center gap-2 disabled:opacity-60 mt-2"
        >
          <span>{submitting ? "Creating account..." : "Create account"}</span>
          {!submitting && <ArrowRight className="w-4 h-4" />}
        </button>
      </form>

      <div className="mt-6 pt-5 border-t border-line flex items-center justify-between text-[11px]">
        <span className="inline-flex items-center gap-1.5 text-shield-400 font-medium">
          <ShieldCheck className="w-3.5 h-3.5" />
          Original files preserved
        </span>
        <Link
          to="/login"
          className="text-ledger-700 hover:underline font-semibold"
        >
          Have an account?
        </Link>
      </div>
    </AuthExperience>
  );
}
