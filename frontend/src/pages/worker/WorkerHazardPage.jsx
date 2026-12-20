import React, { useEffect, useState } from "react";
import { AlertCircle, PhoneCall } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function WorkerHazardPage() {
  const { sites } = useAuth();
  const [worker, setWorker] = useState(null);
  const [form, setForm] = useState({ incident_type: "slip_ice", severity: "high", title: "", description: "" });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.listWorkers().then((l) => setWorker(l[0])).catch(() => {});
  }, []);

  const siteId = worker?.site_id || sites[0]?.id;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!siteId) return;
    setError("");
    setMsg("");
    try {
      await api.createIncident({ site_id: siteId, worker_id: worker?.id, ...form });
      setMsg("Hazard sent to your manager. Check Important Messages for their reply.");
      setForm({ incident_type: "slip_ice", severity: "high", title: "", description: "" });
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAssist = async () => {
    if (!siteId) return;
    setError("");
    try {
      await api.requestSupervisorAssistance(siteId, "Need immediate help on site.");
      setMsg("Help request sent! Your manager has been alerted with sound.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-lg font-bold text-ink flex items-center gap-2">
          <AlertCircle className="h-5 w-5 text-[#C24B5F]" /> Report a Hazard
        </h1>
        <button
          type="button"
          onClick={handleAssist}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#C24B5F] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#AA3E51]"
        >
          <PhoneCall className="h-3.5 w-3.5" /> Call Help
        </button>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {msg && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{msg}</div>}

      <form onSubmit={handleSubmit} className="frost-card rounded-2xl p-5 space-y-3.5 text-xs">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "slip_ice", label: "Ice / Slip" },
            { id: "cold_stress", label: "Too Cold / Numb" },
            { id: "hazard", label: "Fog / Wind" },
            { id: "machinery", label: "Equipment" },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setForm({ ...form, incident_type: opt.id })}
              className={`rounded-xl border px-3 py-1.5 font-semibold ${
                form.incident_type === opt.id
                  ? "border-frost-500 bg-pastel-ice text-frost-600"
                  : "border-mist-200 bg-mist-50 text-ink-secondary"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <select
          value={form.severity}
          onChange={(e) => setForm({ ...form, severity: e.target.value })}
          className="frost-input w-full px-3 py-2 text-sm"
        >
          <option value="moderate">Moderate — be careful</option>
          <option value="high">High — fix soon</option>
          <option value="critical">Urgent — stop work</option>
        </select>

        <input
          required
          placeholder="Short summary (e.g. Ice near ladder)"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          className="frost-input w-full px-3 py-2 text-sm"
        />
        <textarea
          required
          rows={3}
          placeholder="Where is it?"
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          className="frost-input w-full px-3 py-2 text-sm"
        />
        <button type="submit" className="w-full rounded-xl bg-frost-500 py-2.5 text-sm font-semibold text-white hover:bg-frost-600">
          Send Report
        </button>
      </form>
    </div>
  );
}
