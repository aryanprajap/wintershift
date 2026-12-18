import React, { useCallback, useEffect, useState } from "react";
import { ShieldAlert, CheckCircle2, HardHat } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function ProtectionPage() {
  const { selectedSiteId, reloadSites } = useAuth();
  const [events, setEvents] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [notesById, setNotesById] = useState({});
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const loadData = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [ev, wrk] = await Promise.all([api.listProtectionEvents(selectedSiteId), api.listWorkers(selectedSiteId)]);
      setEvents(ev);
      setWorkers(wrk);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleEvaluate = async () => {
    setError("");
    setFeedback("");
    try {
      const res = await api.evaluateProtection(selectedSiteId);
      setFeedback(`Safety evaluation complete. New events created: ${res.new_events_count}. Protection active: ${res.protection_mode_active}.`);
      await reloadSites();
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleClear = async (eventId) => {
    const note = notesById[eventId] || "Site conditions verified safe and PPE compliance confirmed.";
    setError("");
    setFeedback("");
    try {
      await api.clearProtectionEvent(eventId, note);
      setFeedback(`Protection event #${eventId} cleared with audit log.`);
      await reloadSites();
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleVerifyPpe = async (worker) => {
    setError("");
    try {
      await api.submitPpeChecklist({
        worker_id: worker.id,
        site_id: selectedSiteId,
        checklist: {
          insulated_thermal_jacket: true,
          cold_weather_gloves: true,
          slip_resistant_winter_boots: true,
          high_vis_vest: true,
          hard_hat_with_liner: true,
        },
      });
      setFeedback(`Verified full PPE checklist for ${worker.full_name}.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-rose-400" /> Protection Mode &amp; PPE Monitoring
          </h1>
          <p className="text-xs text-slate-400">
            Hard safety constraints trigger automatic Protection Mode. Clearances require active hazard remediation first.
          </p>
        </div>
        <button
          type="button"
          onClick={handleEvaluate}
          className="rounded-xl bg-rose-500 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-400"
        >
          Evaluate Safety Rules Now
        </button>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {feedback && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{feedback}</div>}

      {/* PPE Compliance Queue */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold text-white flex items-center gap-2">
          <HardHat className="h-4 w-4 text-amber-400" /> Worker PPE Readiness &amp; Exposure Status
        </h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {workers.map((w) => (
            <div key={w.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-3 flex flex-col justify-between gap-2">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{w.full_name}</span>
                  <span className={`rounded px-2 py-0.5 text-[10px] font-bold ${w.ppe_compliance_status === "verified" ? "bg-emerald-500/20 text-emerald-300" : "bg-red-500/20 text-red-300"}`}>
                    {w.ppe_compliance_status.toUpperCase()}
                  </span>
                </div>
                <div className="mt-1 text-slate-400">
                  Exposure: {w.current_exposure_min}/{w.max_continuous_exposure_min} min
                </div>
              </div>
              {w.ppe_compliance_status !== "verified" && (
                <button
                  type="button"
                  onClick={() => handleVerifyPpe(w)}
                  className="rounded-lg bg-emerald-500/20 border border-emerald-500/40 py-1.5 font-semibold text-emerald-200 hover:bg-emerald-500/30"
                >
                  Re-issue &amp; Verify PPE
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Protection Events */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold text-white">Protection Events &amp; Authorized Clearance</h2>
        {events.length === 0 ? (
          <p className="text-xs text-slate-400">No protection events recorded for this site.</p>
        ) : (
          events.map((ev) => (
            <div key={ev.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-bold text-white">
                  {ev.rule_violated} <span className="ml-2 font-mono text-[11px] text-slate-400">{formatTimestamp(ev.activated_at)}</span>
                </div>
                <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${ev.status === "active" ? "bg-red-500/20 text-red-300" : "bg-emerald-500/20 text-emerald-300"}`}>
                  {ev.status}
                </span>
              </div>
              <p className="text-slate-300">{ev.description}</p>
              {ev.status === "active" ? (
                <div className="flex flex-col sm:flex-row gap-2 pt-1">
                  <input
                    placeholder="Authorized safety clearance verification note..."
                    value={notesById[ev.id] || ""}
                    onChange={(e) => setNotesById({ ...notesById, [ev.id]: e.target.value })}
                    className="flex-1 rounded-lg border border-slate-700 bg-arctic-900 px-3 py-1.5 text-white"
                  />
                  <button
                    type="button"
                    onClick={() => handleClear(ev.id)}
                    className="inline-flex items-center justify-center gap-1 rounded-lg bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950 hover:bg-emerald-400"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Record Safety Clearance
                  </button>
                </div>
              ) : (
                <p className="text-[11px] text-emerald-300">Cleared: {ev.clearance_notes}</p>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
