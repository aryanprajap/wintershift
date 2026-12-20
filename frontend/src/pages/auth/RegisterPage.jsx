import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Snowflake, ArrowRight } from "lucide-react";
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
    <div className="min-h-screen bg-gradient-to-br from-[#F4F7FB] via-[#EDF2F9] to-[#F3EFFA] flex items-center justify-center p-4 sm:p-8">
      <div className="w-full max-w-lg rounded-3xl bg-white border border-mist-200 shadow-pop p-7 sm:p-9">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-frost-500 text-white flex items-center justify-center">
            <Snowflake className="h-4 w-4" />
          </div>
          <span className="text-base font-bold text-ink">FrostIQ</span>
        </div>

        <h1 className="mt-5 text-2xl font-bold tracking-tight text-ink">Create your workspace</h1>
        <p className="mt-1 text-xs text-ink-muted">Set up your organization and manager account.</p>

        {error && (
          <div className="mt-4 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Organization Name</label>
            <input
              required
              value={form.organization_name}
              onChange={(e) => setForm({ ...form, organization_name: e.target.value })}
              placeholder="Alpine Builders"
              className="frost-input w-full px-3.5 py-2.5 text-sm"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1">Industry</label>
              <select
                value={form.industry_type}
                onChange={(e) => setForm({ ...form, industry_type: e.target.value })}
                className="frost-input w-full px-3.5 py-2.5 text-sm"
              >
                <option value="construction">Construction</option>
                <option value="logistics">Logistics</option>
                <option value="municipal">Municipal</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1">Voice Language</label>
              <select
                value={form.preferred_language}
                onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                className="frost-input w-full px-3.5 py-2.5 text-sm"
              >
                <option value="en">English</option>
                <option value="hinglish">Hinglish</option>
                <option value="hi">Hindi (हिन्दी)</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Your Full Name</label>
            <input
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              placeholder="Aryan Prajapati"
              className="frost-input w-full px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Work Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="you@company.com"
              className="frost-input w-full px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="At least 8 characters"
              className="frost-input w-full px-3.5 py-2.5 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-frost-500 py-2.5 text-sm font-semibold text-white hover:bg-frost-600 transition disabled:opacity-60"
          >
            {loading ? "Creating..." : "Create Workspace"}
            {!loading && <ArrowRight className="h-4 w-4" />}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-ink-muted">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-frost-500 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
