import React, { useEffect, useState } from "react";
import { HardHat, AlertTriangle } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

const PPE_ITEMS = [
  { key: "insulated_thermal_jacket", label: "Warm Thermal Jacket" },
  { key: "cold_weather_gloves", label: "Insulated Gloves" },
  { key: "slip_resistant_winter_boots", label: "Winter Grip Boots" },
  { key: "high_vis_vest", label: "High-Visibility Vest" },
  { key: "hard_hat_with_liner", label: "Hard Hat with Liner" },
];

export function WorkerPPEPage() {
  const { reloadSites } = useAuth();
  const [worker, setWorker] = useState(null);
  const [checklist, setChecklist] = useState(Object.fromEntries(PPE_ITEMS.map((i) => [i.key, true])));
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
      setMsg(res.ppe_compliance_status === "verified" ? "Gear check saved — you're all set." : "Missing item noted and sent to your manager.");
      await reloadSites();
      const updated = await api.listWorkers();
      setWorker(updated[0]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleReportMissing = async (itemKey, itemLabel) => {
    if (!worker) return;
    setError("");
    setMsg("");
    try {
      await api.reportMissingPpe({
        worker_id: worker.id,
        site_id: worker.site_id,
        missing_items: [itemKey],
        notes: missingNotes || `Missing ${itemLabel}`,
      });
      setMsg(`Reported missing ${itemLabel}. Your manager has been notified.`);
      setChecklist((prev) => ({ ...prev, [itemKey]: false }));
      await reloadSites();
      const updated = await api.listWorkers();
      setWorker(updated[0]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-ink flex items-center gap-2">
        <HardHat className="h-5 w-5 text-[#C68B2C]" /> Safety Gear Check
      </h1>
      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {msg && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{msg}</div>}

      <form onSubmit={handleSubmitChecklist} className="frost-card rounded-2xl p-4 space-y-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="font-bold text-ink">Check your winter gear before going out</span>
          <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${worker?.ppe_compliance_status === "verified" ? "bg-[#E8F5EE] text-[#2B6B4D]" : "bg-[#FCE8EC] text-[#963042]"}`}>
            {worker?.ppe_compliance_status === "verified" ? "Ready" : "Missing item"}
          </span>
        </div>
        {PPE_ITEMS.map((item) => (
          <div key={item.key} className="frost-surface flex items-center justify-between rounded-xl p-3">
            <label className="flex items-center gap-2.5 text-ink font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(checklist[item.key])}
                onChange={(e) => setChecklist({ ...checklist, [item.key]: e.target.checked })}
                className="accent-[#3D8B68]"
              />
              {item.label}
            </label>
            <button
              type="button"
              onClick={() => handleReportMissing(item.key, item.label)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#F2C0CA] bg-[#FCE8EC] px-2.5 py-1 text-[11px] font-semibold text-[#963042] hover:bg-[#F9D8DF]"
            >
              <AlertTriangle className="h-3 w-3" /> Missing
            </button>
          </div>
        ))}
        <input
          placeholder="Optional note (e.g. gloves are wet)..."
          value={missingNotes}
          onChange={(e) => setMissingNotes(e.target.value)}
          className="frost-input w-full px-3 py-2 text-xs"
        />
        <button type="submit" className="w-full rounded-xl bg-[#3D8B68] py-2.5 font-semibold text-white hover:bg-[#317254]">
          Save Gear Check
        </button>
      </form>
    </div>
  );
}
