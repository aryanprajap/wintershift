import React, { useCallback, useEffect, useState } from "react";
import { ThermometerSnowflake, Coffee, Droplets } from "lucide-react";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function WorkerBreaksSafetyPage() {
  const [worker, setWorker] = useState(null);
  const [risk, setRisk] = useState(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [wList, r] = await Promise.all([api.listWorkers(), api.getMyWorkerRisk()]);
      setWorker(wList[0]);
      setRisk(r);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const logBreak = async (logType) => {
    setError("");
    setMsg("");
    try {
      await api.logBreak({
        worker_id: worker?.id,
        log_type: logType,
        duration_minutes: 15,
        notes: "Logged by worker",
      });
      setMsg(logType === "warming_break" ? "Warm-up break logged! Stay cozy for 15 minutes." : "Water break logged!");
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const pct = worker ? Math.min(100, (worker.current_exposure_min / Math.max(1, worker.max_continuous_exposure_min)) * 100) : 0;

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-ink flex items-center gap-2">
        <ThermometerSnowflake className="h-5 w-5 text-frost-500" /> Breaks &amp; Warmth
      </h1>
      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {msg && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{msg}</div>}

      {worker && (
        <div className="frost-card rounded-2xl p-5 space-y-3 text-xs">
          <div className="flex justify-between">
            <span className="text-ink-secondary">Time in Cold</span>
            <span className="font-bold tabular-nums text-ink">
              {worker.current_exposure_min} / {worker.max_continuous_exposure_min} min
            </span>
          </div>
          <div className="h-2.5 w-full rounded-full bg-mist-100 overflow-hidden">
            <div
              className={`h-full transition-all ${pct >= 80 ? "bg-[#C24B5F]" : pct >= 50 ? "bg-[#CC6E38]" : "bg-[#6C90C2]"}`}
              style={{ width: `${pct}%` }}
            />
          </div>
          <div className="flex flex-wrap gap-2 pt-1">
            <button
              type="button"
              onClick={() => logBreak("warming_break")}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#3D8B68] px-4 py-2 font-semibold text-white hover:bg-[#317254]"
            >
              <Coffee className="h-4 w-4" /> Take 15m Warm Break
            </button>
            <button
              type="button"
              onClick={() => logBreak("hydration_break")}
              className="inline-flex items-center gap-1.5 rounded-xl border border-frost-200 bg-pastel-ice px-4 py-2 font-semibold text-frost-600"
            >
              <Droplets className="h-4 w-4" /> Water Break
            </button>
          </div>
        </div>
      )}

      <div className="frost-card rounded-2xl p-5 space-y-2 text-xs">
        <h2 className="text-sm font-bold text-ink">Quick Safety Tips</h2>
        {risk?.recommendations?.map((r, idx) => (
          <p key={idx} className="text-ink-secondary">• {r}</p>
        ))}
        <p className="text-frost-600 pt-1">
          • Har {worker?.max_continuous_exposure_min || 60} min baad {worker?.min_rest_minutes || 15} min garam shelter mein rest lein aur garam paani piyen.
        </p>
      </div>
    </div>
  );
}
