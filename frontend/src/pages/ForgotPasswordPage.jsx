import React, { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Mail, Send } from "lucide-react";
import { apiRequest } from "../api/client.js";
import AuthExperience from "../components/AuthExperience.jsx";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [doneMessage, setDoneMessage] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await apiRequest("/auth/forgot-password", {
        method: "POST",
        body: { email: email.trim(), note: note.trim() },
      });
      setDoneMessage(res.message);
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
          Forgot password?
        </h2>
        <p className="text-sm text-muted mt-1 leading-relaxed">
          Enter your email to notify an administrator. They will give you a one-time reset link or temporary password.
        </p>
      </div>

      {error && (
        <div className="mb-4 rounded-lg bg-risk-50 border border-risk-200 px-3.5 py-2.5 text-xs text-risk-700">
          {error}
        </div>
      )}

      {doneMessage ? (
        <div className="space-y-4">
          <div className="rounded-lg bg-shield-50 border border-shield-200 px-4 py-3.5 text-xs text-ink leading-relaxed flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-shield-400 shrink-0 mt-0.5" />
            <span>{doneMessage}</span>
          </div>
          <p className="text-xs text-muted">
            Already received a reset token from your admin?{" "}
            <Link to="/reset-password" className="text-ledger-700 font-semibold hover:underline">
              Enter token now
            </Link>
          </p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="fp-email" className="block text-xs font-semibold text-ink mb-1.5">
              Account email
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="fp-email"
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
            <label htmlFor="fp-note" className="block text-xs font-semibold text-ink mb-1.5">
              Short note for admin (optional)
            </label>
            <input
              id="fp-note"
              type="text"
              maxLength={300}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="ledger-input w-full px-3.5 py-2.5 text-sm"
              placeholder="e.g. Forgot password before viva demo"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="cyan-cta-btn w-full rounded-lg font-semibold py-2.5 px-4 text-sm inline-flex items-center justify-center gap-2 disabled:opacity-60"
          >
            <Send className="w-4 h-4" />
            <span>{submitting ? "Sending request..." : "Send reset request"}</span>
          </button>

          <p className="text-center text-xs text-muted pt-2">
            Have a reset token already?{" "}
            <Link to="/reset-password" className="text-ledger-700 font-semibold hover:underline">
              Reset with token
            </Link>
          </p>
        </form>
      )}
    </AuthExperience>
  );
}
