import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, KeyRound, Lock } from "lucide-react";
import { apiRequest } from "../api/client.js";
import AuthExperience from "../components/AuthExperience.jsx";

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const [token, setToken] = useState(searchParams.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiRequest("/auth/reset-password", {
        method: "POST",
        body: { token: token.trim(), new_password: newPassword },
      });
      setSuccess(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthExperience>
      <Link
        to="/login"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-ledger-700 mb-5"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        Back to sign in
      </Link>

      <div className="mb-6">
        <h2 className="font-display text-2xl font-bold tracking-tight text-ink">
          Set a new password
        </h2>
        <p className="text-sm text-muted mt-1 leading-relaxed">
          Use the one-time token or link shared by your administrator.
        </p>
      </div>

      {error && (
        <div className="mb-4 rounded-lg bg-risk-50 border border-risk-200 px-3.5 py-2.5 text-xs text-risk-700">
          {error}
        </div>
      )}

      {success ? (
        <div className="space-y-4">
          <div className="rounded-lg bg-shield-50 border border-shield-200 px-4 py-3.5 text-xs text-ink flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-shield-400 shrink-0 mt-0.5" />
            <span>{success}</span>
          </div>
          <Link
            to="/login"
            className="cyan-cta-btn w-full rounded-lg font-semibold py-2.5 px-4 text-sm inline-flex items-center justify-center"
          >
            Go to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="rp-token" className="block text-xs font-semibold text-ink mb-1.5">
              One-time reset token
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="rp-token"
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="ledger-input w-full pl-10 pr-3.5 py-2.5 text-xs font-mono"
                placeholder="Paste token from admin"
              />
            </div>
          </div>

          <div>
            <label htmlFor="rp-new" className="block text-xs font-semibold text-ink mb-1.5">
              New password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="rp-new"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="ledger-input w-full pl-10 pr-10 py-2.5 text-sm"
                placeholder="At least 8 characters"
              />
              <button
                type="button"
                onClick={() => setShowPassword((s) => !s)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="rp-confirm" className="block text-xs font-semibold text-ink mb-1.5">
              Confirm new password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="rp-confirm"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="ledger-input w-full pl-10 pr-3.5 py-2.5 text-sm"
                placeholder="Re-enter new password"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="cyan-cta-btn w-full rounded-lg font-semibold py-2.5 px-4 text-sm disabled:opacity-60"
          >
            {submitting ? "Updating password..." : "Update password"}
          </button>
        </form>
      )}
    </AuthExperience>
  );
}
