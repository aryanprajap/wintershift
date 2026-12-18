import React, { useEffect, useState } from "react";
import { AlertOctagon, PhoneCall } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function WorkerHazardPage() {
  const { sites } = useAuth();
  const [worker, setWorker] = useState(null);
  const [form, setForm] = useState({ incident_type: "hazard", severity: "high", title: "", description: "" });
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
      setMsg("Hazard report submitted and supervisor alert triggered.");
      setForm({ incident_type: "hazard", severity: "high", title: "", description: "" });
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAssist = async () => {
    if (!siteId) return;
    setError("");
    try {
      await api.requestSupervisorAssistance(siteId, "Urgent supervisor assistance requested by worker.");
      setMsg("Supervisor assistance request dispatched immediately.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-lg font-bold text-white flex items-center gap-2">
          <AlertOctagon className="h-5 w-5 text-rose-400" /> Report Hazard or Request Help
        </h1>
        <button
          type="button"
          onClick={handleAssist}
          className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3 py-2 text-xs font-semibold text-white hover:bg-rose-500"
        >
          <PhoneCall className="h-3.5 w-3.5" /> Supervisor Assist
        </button>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{msg}</div>}

      <form onSubmit={handleSubmit} className="frost-card rounded-2xl p-4 space-y-3 text-xs">
        <select value={form.incident_type} onChange={(e) => setForm({ ...form, incident_type: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2.5 text-white">
          <option value="hazard">Unsafe Weather / Fog / Visibility</option>
          <option value="slip_ice">Ice / Slippery Surface</option>
          <option value="machinery">Unsafe Machinery Condition</option>
          <option value="cold_stress">Cold Stress / Numbness Symptoms</option>
        </select>
        <select value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2.5 text-white">
          <option value="moderate">Moderate Severity</option>
          <option value="high">High Severity</option>
          <option value="critical">Critical — Stop Work Needed</option>
        </select>
        <input required placeholder="Short Summary (e.g. Heavy ice on Deck 3 ladder)" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2.5 text-white" />
        <textarea required rows={3} placeholder="Describe hazard location and condition..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2.5 text-white" />
        <button type="submit" className="w-full rounded-xl bg-amber-500 py-2.5 font-semibold text-slate-950 hover:bg-amber-400">
          Submit Hazard Report
        </button>
      </form>
    </div>
  );
}
