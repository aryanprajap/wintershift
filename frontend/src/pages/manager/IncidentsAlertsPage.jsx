import React, { useCallback, useEffect, useState } from "react";
import { BellRing, Check } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function IncidentsAlertsPage() {
  const { selectedSiteId } = useAuth();
  const [incidents, setIncidents] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ incident_type: "hazard", severity: "high", title: "", description: "" });

  const loadData = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [inc, al] = await Promise.all([api.listIncidents(selectedSiteId), api.listAlerts(selectedSiteId)]);
      setIncidents(inc);
      setAlerts(al);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateIncident = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createIncident({ site_id: selectedSiteId, ...form });
      setForm({ incident_type: "hazard", severity: "high", title: "", description: "" });
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold text-white flex items-center gap-2">
        <BellRing className="h-5 w-5 text-amber-400" /> Incidents &amp; Supervisor Alerts
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-white">Real-Time Alerts Queue</h2>
          {alerts.length === 0 ? (
            <p className="text-xs text-slate-400">No active alerts.</p>
          ) : (
            alerts.map((a) => (
              <div key={a.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-3 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-white">{a.title}</span>
                  <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${a.is_acknowledged ? "bg-slate-800 text-slate-400" : "bg-rose-500/20 text-rose-300"}`}>
                    {a.is_acknowledged ? "ACK" : a.severity}
                  </span>
                </div>
                <p className="text-slate-300">{a.message}</p>
                {!a.is_acknowledged && (
                  <button
                    type="button"
                    onClick={() => api.acknowledgeAlert(a.id).then(loadData)}
                    className="inline-flex items-center gap-1 rounded bg-sky-500/20 px-2.5 py-1 text-[11px] font-semibold text-sky-300 hover:bg-sky-500/30"
                  >
                    <Check className="h-3 w-3" /> Acknowledge Alert
                  </button>
                )}
              </div>
            ))
          )}
        </div>

        <div className="space-y-4">
          <form onSubmit={handleCreateIncident} className="frost-card rounded-2xl p-5 space-y-3 text-xs">
            <h2 className="text-sm font-bold text-white">Log Site Hazard / Incident</h2>
            <div className="grid grid-cols-2 gap-2">
              <select value={form.incident_type} onChange={(e) => setForm({ ...form, incident_type: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white">
                <option value="hazard">Site Hazard</option>
                <option value="slip_ice">Ice / Slip Hazard</option>
                <option value="machinery">Machinery Issue</option>
                <option value="cold_stress">Cold Stress</option>
                <option value="missing_ppe">Missing PPE</option>
              </select>
              <select value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white">
                <option value="moderate">Moderate</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <input required placeholder="Incident Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <textarea required rows={2} placeholder="Detailed observation..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <button type="submit" className="rounded-xl bg-amber-500 px-4 py-2 font-semibold text-slate-950 hover:bg-amber-400">
              Submit Incident
            </button>
          </form>

          <div className="frost-card rounded-2xl p-5 space-y-2.5 text-xs">
            <h2 className="text-sm font-bold text-white">Incident Log</h2>
            {incidents.map((inc) => (
              <div key={inc.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{inc.title}</span>
                  <select
                    value={inc.status}
                    onChange={(e) => api.updateIncident(inc.id, e.target.value).then(loadData)}
                    className="rounded border border-slate-700 bg-arctic-900 px-2 py-0.5 text-[11px] text-white"
                  >
                    <option value="open">open</option>
                    <option value="investigating">investigating</option>
                    <option value="resolved">resolved</option>
                  </select>
                </div>
                <p className="text-slate-300">{inc.description}</p>
                <div className="text-[10px] text-slate-500">{inc.incident_type} • {formatTimestamp(inc.created_at)}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
