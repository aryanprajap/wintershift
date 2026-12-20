import React, { useCallback, useEffect, useState } from "react";
import { ShieldCheck, CheckCircle2, HardHat, ClipboardCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

const PRECAUTIONS = [
  { id: "layers", label: "Thermal layers & dry spare gloves ready" },
  { id: "boots", label: "Slip-resistant winter boots inspected" },
  { id: "shelter", label: "Heated warming shelter & hot water stocked" },
  { id: "walkways", label: "Icy ramps, ladders & gates salted/checked" },
  { id: "buddy", label: "Buddy check-in paired for outdoor tasks" },
  { id: "visibility", label: "High-vis vests & lighting beacons active" },
];

export function ProtectionPage() {
  const { selectedSiteId, reloadSites } = useAuth();
  const [events, setEvents] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [notesById, setNotesById] = useState({});
  const [checks, setChecks] = useState({ layers: true, boots: true, shelter: true, walkways: false, buddy: false, visibility: true });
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
      setFeedback(
        res.protection_mode_active
          ? "Safety check complete — active hold in place."
          : "Safety check complete — site looks clear."
      );
      await reloadSites();
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleClear = async (eventId) => {
    const note = notesById[eventId] || "Site checked and safe to resume.";
    setError("");
    setFeedback("");
    try {
      await api.clearProtectionEvent(eventId, note);
      setFeedback("Safety hold cleared and crew notified.");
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
      setFeedback(`Gear verified for ${worker.full_name} — worker notified.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const checkedCount = Object.values(checks).filter(Boolean).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-frost-500" /> Safety &amp; PPE
          </h1>
          <p className="text-xs text-ink-muted">Daily precautions, crew gear status, and active holds.</p>
        </div>
        <button
          type="button"
          onClick={handleEvaluate}
          className="rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600"
        >
          Run Safety Check
        </button>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {feedback && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{feedback}</div>}

      {/* Daily Precautions Checklist */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink flex items-center gap-2">
            <ClipboardCheck className="h-4 w-4 text-[#3D8B68]" /> Precautions Checklist
          </h2>
          <span className="rounded-full bg-[#E8F5EE] text-[#2B6B4D] px-2.5 py-0.5 text-[11px] font-semibold tabular-nums">
            {checkedCount} / {PRECAUTIONS.length} done
          </span>
        </div>
        <div className="h-1.5 rounded-full bg-mist-100 overflow-hidden">
          <div
            className="h-full bg-[#5CA483] transition-all"
            style={{ width: `${(checkedCount / PRECAUTIONS.length) * 100}%` }}
          />
        </div>
        <div className="grid sm:grid-cols-2 gap-2.5 pt-1">
          {PRECAUTIONS.map((item) => (
            <label
              key={item.id}
              className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs cursor-pointer transition ${
                checks[item.id]
                  ? "border-[#BFE2CF] bg-[#E8F5EE]/70 text-[#2B6B4D]"
                  : "border-mist-200 bg-mist-50 text-ink-secondary"
              }`}
            >
              <input
                type="checkbox"
                checked={Boolean(checks[item.id])}
                onChange={(e) => setChecks({ ...checks, [item.id]: e.target.checked })}
                className="accent-[#3D8B68]"
              />
              <span className="font-medium">{item.label}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Crew PPE */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold text-ink flex items-center gap-2">
          <HardHat className="h-4 w-4 text-[#C68B2C]" /> Crew Gear Status
        </h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {workers.map((w) => (
            <div key={w.id} className="frost-surface rounded-xl p-3.5 flex flex-col justify-between gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-ink">{w.full_name}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    w.ppe_compliance_status === "verified"
                      ? "bg-[#E8F5EE] text-[#2B6B4D]"
                      : "bg-[#FCE8EC] text-[#963042]"
                  }`}
                >
                  {w.ppe_compliance_status === "verified" ? "Ready" : "Missing"}
                </span>
              </div>
              <div className="text-ink-muted tabular-nums">
                Cold time: {w.current_exposure_min} / {w.max_continuous_exposure_min} min
              </div>
              {w.ppe_compliance_status !== "verified" && (
                <button
                  type="button"
                  onClick={() => handleVerifyPpe(w)}
                  className="rounded-lg bg-[#E8F5EE] border border-[#BFE2CF] py-1.5 text-xs font-semibold text-[#2B6B4D] hover:bg-[#D7EFE2]"
                >
                  Mark Gear Verified
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Safety Holds */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold text-ink">Active Safety Holds</h2>
        {events.length === 0 ? (
          <p className="text-xs text-ink-muted">No safety holds right now.</p>
        ) : (
          events.map((ev) => (
            <div key={ev.id} className="frost-surface rounded-xl p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-ink">
                  {ev.rule_violated.replace(/_/g, " ")}
                  <span className="ml-2 font-normal text-[11px] text-ink-muted">{formatTimestamp(ev.activated_at)}</span>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold capitalize ${
                    ev.status === "active" ? "bg-[#FCE8EC] text-[#963042]" : "bg-[#E8F5EE] text-[#2B6B4D]"
                  }`}
                >
                  {ev.status}
                </span>
              </div>
              <p className="text-ink-secondary">{ev.description}</p>
              {ev.status === "active" ? (
                <div className="flex flex-col sm:flex-row gap-2 pt-1">
                  <input
                    placeholder="Add a short note to clear..."
                    value={notesById[ev.id] || ""}
                    onChange={(e) => setNotesById({ ...notesById, [ev.id]: e.target.value })}
                    className="frost-input flex-1 px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => handleClear(ev.id)}
                    className="inline-flex items-center justify-center gap-1 rounded-xl bg-[#3D8B68] px-3.5 py-1.5 font-semibold text-white hover:bg-[#317254]"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Clear Hold
                  </button>
                </div>
              ) : (
                <p className="text-[11px] text-[#2B6B4D]">Cleared: {ev.clearance_notes}</p>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
