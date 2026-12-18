import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Building2, Snowflake } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { extractErrorMessage } from "../../utils/formatters";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    organization_name: "",
    industry_type: "construction",
    full_name: "",
    email: "",
    password: "",
    preferred_language: "en",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await register(form);
      navigate("/manager");
    } catch (err) {
      setError(extractErrorMessage(err, "Registration failed."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-arctic-950 flex items-center justify-center px-4 py-10">
      <div className="frost-card w-full max-w-lg rounded-2xl p-6 sm:p-8">
        <div className="flex items-center gap-2 text-sky-300 text-xs font-semibold">
          <Snowflake className="h-4 w-4" /> WinterShift Organization Onboarding
        </div>
        <h1 className="mt-2 text-2xl font-bold text-white flex items-center gap-2">
          <Building2 className="h-5 w-5 text-sky-400" />
          Create Manager &amp; Organization
        </h1>

        {error && (
          <div className="mt-4 rounded-lg border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
          <div>
            <label className="block text-xs text-slate-300 mb-1">Organization Name</label>
            <input
              required
              value={form.organization_name}
              onChange={(e) => setForm({ ...form, organization_name: e.target.value })}
              placeholder="Alpine Builders Pvt Ltd"
              className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-300 mb-1">Primary Industry</label>
              <select
                value={form.industry_type}
                onChange={(e) => setForm({ ...form, industry_type: e.target.value })}
                className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
              >
                <option value="construction">Construction &amp; Infrastructure</option>
                <option value="logistics">Logistics &amp; Transportation</option>
                <option value="municipal">Municipal &amp; Public Services</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Copilot Language</label>
              <select
                value={form.preferred_language}
                onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
              >
                <option value="en">English</option>
                <option value="hinglish">Hinglish</option>
                <option value="hi">Hindi</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Manager Full Name</label>
            <input
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              placeholder="Aryan Prajapati"
              className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-sky-500 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            {loading ? "Creating Account..." : "Create Organization"}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-slate-400">
          Already registered?{" "}
          <Link to="/login" className="text-sky-400 hover:underline">
            Back to Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}
