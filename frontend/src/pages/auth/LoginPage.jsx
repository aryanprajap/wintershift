import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Snowflake, ShieldCheck, LogIn, UserCheck } from "lucide-react";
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
      setError(extractErrorMessage(err, "Login failed."));
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (demoEmail, demoPass) => {
    setEmail(demoEmail);
    setPassword(demoPass);
  };

  return (
    <div className="min-h-screen bg-arctic-950 flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-4xl grid md:grid-cols-2 gap-6 items-stretch">
        <div className="frost-card rounded-2xl p-6 sm:p-8 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/30 bg-sky-500/10 px-3 py-1 text-xs font-semibold text-sky-300">
              <Snowflake className="h-4 w-4" />
              WinterShift Platform
            </div>
            <h1 className="mt-4 text-3xl font-bold tracking-tight text-white">
              Predict. Optimize. Protect.
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-slate-300">
              Intelligent winter workforce scheduling, explainable risk intelligence, OR-Tools optimization, Protection Mode safety controls, and bilingual voice copilots.
            </p>
            <div className="mt-6 rounded-xl border border-slate-700/80 bg-arctic-900/80 p-4 space-y-2.5">
              <p className="text-xs font-semibold uppercase tracking-wider text-sky-300">
                Labelled Hackathon Demo Accounts
              </p>
              <button
                type="button"
                onClick={() => fillDemo("manager@wintershift.demo", "WinterManager#2026")}
                className="w-full flex items-center justify-between rounded-lg border border-slate-700 bg-arctic-950 px-3 py-2 text-left text-xs hover:border-sky-400"
              >
                <div>
                  <div className="font-semibold text-white">Manager Portal Demo</div>
                  <div className="font-mono text-[11px] text-slate-400">manager@wintershift.demo</div>
                </div>
                <span className="rounded bg-sky-500/20 px-2 py-0.5 text-sky-300">Fill</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo("rohan.worker@wintershift.demo", "WinterWorker#2026")}
                className="w-full flex items-center justify-between rounded-lg border border-slate-700 bg-arctic-950 px-3 py-2 text-left text-xs hover:border-emerald-400"
              >
                <div>
                  <div className="font-semibold text-white">Worker Portal Demo (Rohan)</div>
                  <div className="font-mono text-[11px] text-slate-400">rohan.worker@wintershift.demo</div>
                </div>
                <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-emerald-300">Fill</span>
              </button>
            </div>
          </div>
          <p className="mt-6 text-[11px] text-slate-400 flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-sky-400 shrink-0" />
            Decision-support prototype — deterministic safety rules override experimental ML predictions.
          </p>
        </div>

        <div className="frost-card rounded-2xl p-6 sm:p-8 flex flex-col justify-center">
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <UserCheck className="h-5 w-5 text-sky-400" />
            Sign In to WinterShift
          </h2>
          <p className="mt-1 text-xs text-slate-400">Access Manager Operations or Mobile-First Worker Portal.</p>

          {(error || backendError) && (
            <div className="mt-4 rounded-lg border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">
              {error || backendError}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="manager@wintershift.demo"
                className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3.5 py-2.5 text-sm text-white focus:border-sky-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3.5 py-2.5 text-sm text-white focus:border-sky-400 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-500 px-4 py-3 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <LogIn className="h-4 w-4" />
              {loading ? "Signing In..." : "Sign In"}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-400">
            Setting up a new organization?{" "}
            <Link to="/register" className="font-semibold text-sky-400 hover:underline">
              Register Manager Account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
