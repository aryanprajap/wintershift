import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Snowflake, ArrowRight, ShieldCheck, Users, SunSnow } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { extractErrorMessage } from "../../utils/formatters";

export function LoginPage() {
  const { login, backendError } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const usr = await login(email, password);
      navigate(usr.role === "worker" ? "/worker" : "/manager");
    } catch (err) {
      setError(extractErrorMessage(err, "Sign in failed. Please check your credentials."));
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (demoEmail, demoPass) => {
    setEmail(demoEmail);
    setPassword(demoPass);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#F4F7FB] via-[#EDF2F9] to-[#F3EFFA] flex items-center justify-center p-4 sm:p-8">
      <div className="w-full max-w-5xl rounded-3xl bg-white border border-mist-200 shadow-pop overflow-hidden grid lg:grid-cols-12">
        {/* Left Calm Pastel Brand Panel */}
        <div className="lg:col-span-6 p-8 sm:p-10 bg-gradient-to-br from-[#EAF1F9] via-[#EEF2FA] to-[#F2EEFA] flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-mist-200">
          <div>
            <div className="inline-flex items-center gap-2.5">
              <div className="h-10 w-10 rounded-2xl bg-frost-500 text-white flex items-center justify-center shadow-sm">
                <Snowflake className="h-5 w-5" />
              </div>
              <div>
                <div className="text-lg font-bold tracking-tight text-ink">FrostIQ</div>
                <div className="text-[11px] font-medium text-ink-muted">Winter Workforce Safety</div>
              </div>
            </div>

            <h1 className="mt-10 text-3xl sm:text-4xl font-bold tracking-tight text-ink leading-tight">
              Predict. Optimize. Protect.
            </h1>
            <p className="mt-3 text-sm text-ink-secondary max-w-sm">
              Keep cold-weather crews safe, scheduled, and connected in one calm workspace.
            </p>

            <div className="mt-8 grid gap-3">
              {[
                { icon: SunSnow, title: "Live Weather & Risk", sub: "Clear reasons behind every safety score", bg: "bg-white/75" },
                { icon: Users, title: "Smart Crew Scheduling", sub: "Balances safety and daily productivity", bg: "bg-white/75" },
                { icon: ShieldCheck, title: "Instant Two-Way Alerts", sub: "Direct help requests and manager replies", bg: "bg-white/75" },
              ].map(({ icon: Icon, title, sub, bg }) => (
                <div key={title} className={`flex items-center gap-3.5 rounded-2xl ${bg} border border-white px-4 py-3`}>
                  <div className="h-9 w-9 rounded-xl bg-pastel-ice text-frost-500 flex items-center justify-center shrink-0">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-ink">{title}</div>
                    <div className="text-[11px] text-ink-muted">{sub}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-8 text-[11px] text-ink-muted">FrostIQ Enterprise Safety Suite</div>
        </div>

        {/* Right Sign-In Form */}
        <div className="lg:col-span-6 p-8 sm:p-10 flex flex-col justify-center bg-white">
          <div className="max-w-sm w-full mx-auto">
            <h2 className="text-2xl font-bold tracking-tight text-ink">Welcome back</h2>
            <p className="mt-1 text-sm text-ink-muted">Sign in to your FrostIQ workspace.</p>

            {(error || backendError) && (
              <div className="mt-4 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">
                {error || backendError}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-medium text-ink-secondary mb-1.5">Work Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="manager@wintershift.demo"
                  className="frost-input w-full px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-ink-secondary mb-1.5">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="frost-input w-full px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-frost-500 px-4 py-3 text-sm font-semibold text-white hover:bg-frost-600 transition disabled:opacity-60 shadow-sm"
              >
                {loading ? "Signing in..." : "Sign in"}
                {!loading && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            {/* Clean Demo Quick-Fill */}
            <div className="mt-7 pt-6 border-t border-mist-200 space-y-2.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Quick Demo Sign-In
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => fillDemo("manager@wintershift.demo", "WinterManager#2026")}
                  className="rounded-xl border border-mist-200 bg-mist-50 px-3 py-2.5 text-left hover:border-frost-400 hover:bg-pastel-ice transition"
                >
                  <div className="text-xs font-semibold text-ink">Manager Portal Demo</div>
                  <div className="text-[10px] text-ink-muted truncate">manager@wintershift.demo</div>
                </button>
                <button
                  type="button"
                  onClick={() => fillDemo("rohan.worker@wintershift.demo", "WinterWorker#2026")}
                  className="rounded-xl border border-mist-200 bg-mist-50 px-3 py-2.5 text-left hover:border-[#8BC9A8] hover:bg-pastel-mint transition"
                >
                  <div className="text-xs font-semibold text-ink">Worker Demo (Rohan)</div>
                  <div className="text-[10px] text-ink-muted truncate">rohan.worker@wintershift.demo</div>
                </button>
              </div>
            </div>

            <p className="mt-6 text-center text-xs text-ink-muted">
              New organization?{" "}
              <Link to="/register" className="font-semibold text-frost-500 hover:underline">
                Create workspace
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
