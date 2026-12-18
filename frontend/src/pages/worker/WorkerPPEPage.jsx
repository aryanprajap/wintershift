import React, { useEffect, useState } from "react";
import { HardHat, AlertTriangle } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

const PPE_ITEMS = [
  { key: "insulated_thermal_jacket", label: "Insulated Thermal Jacket" },
  { key: "cold_weather_gloves", label: "Insulated Cold-Weather Gloves" },
  { key: "slip_resistant_winter_boots", label: "Slip-Resistant Winter Boots" },
  { key: "high_vis_vest", label: "High-Visibility Safety Vest" },
  { key: "hard_hat_with_liner", label: "Hard Hat with Thermal Liner" },
];

export function WorkerPPEPage() {
  const { user, reloadSites } = useAuth();
  const [worker, setWorker] = useState(null);
  const [checklist, setChecklist] = useState(
    Object.fromEntries(PPE_ITEMS.map((i) => [i.key, true]))
  );
  const [missingNotes, setMissingNotes] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.listWorkers().then((list) => setWorker(list[0])).catch((err) => setError(extractErrorMessage(err)));
  }, []);

  const handleSubmitChecklist = async (e) => {
    e.preventDefault();
    if (!worker) return;
    setError("");
    setMsg("");
    try {
      const res = await api.submitPpeChecklist({
        worker_id: worker.id,
        site_id: worker.site_id,
        checklist,
      });
      setMsg(`PPE Checklist submitted. Status: ${res.ppe_compliance_status.toUpperCase()}`);
      await reloadSites();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleReportMissing = async (itemKey) => {
    if (!worker) return;
    setError("");
    setMsg("");
    try {
      const res = await api.reportMissingPpe({
        worker_id: worker.id,
        site_id: worker.site_id,
        missing_items: [itemKey],
        notes: missingNotes || "Reported from Worker Mobile Portal",
      });
      setMsg(`Missing PPE reported (${itemKey}). Supervisor alert sent & outdoor duty paused for your protection.`);
      setChecklist((prev) => ({ ...prev, [itemKey]: false }));
      await reloadSites();
      const updated = await api.listWorkers();
      setWorker(updated[0]);
      void res;
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-white flex items-center gap-2">
        <HardHat className="h-5 w-5 text-amber-400" /> PPE Checklist &amp; Missing-PPE Report
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {msg && <div className="rounded-xl border border-sky-500/40 bg-sky-500/15 p-3 text-xs text-sky-200">{msg}</div>}

      <form onSubmit={handleSubmitChecklist} className="frost-card rounded-2xl p-4 space-y-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="font-bold text-white">Pre-Shift Winter PPE Verification ({user?.full_name})</span>
          <span className="font-mono text-sky-300 uppercase">{worker?.ppe_compliance_status || "..."}</span>
        </div>
        {PPE_ITEMS.map((item) => (
          <div key={item.key} className="flex items-center justify-between rounded-xl border border-slate-800 bg-arctic-950 p-3">
            <label className="flex items-center gap-2.5 text-slate-200">
              <input
                type="checkbox"
                checked={Boolean(checklist[item.key])}
                onChange={(e) => setChecklist({ ...checklist, [item.key]: e.target.checked })}
              />
              {item.label}
            </label>
            <button
              type="button"
              onClick={() => handleReportMissing(item.key)}
              className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-[11px] font-semibold text-rose-300 hover:bg-rose-500/20"
            >
              <AlertTriangle className="h-3 w-3" /> Report Missing
            </button>
          </div>
        ))}
        <input
          placeholder="Optional note about damaged or missing gear..."
          value={missingNotes}
          onChange={(e) => setMissingNotes(e.target.value)}
          className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white"
        />
        <button type="submit" className="w-full rounded-xl bg-emerald-500 py-2.5 font-semibold text-slate-950 hover:bg-emerald-400">
          Submit PPE Checklist
        </button>
      </form>
    </div>
  );
}
