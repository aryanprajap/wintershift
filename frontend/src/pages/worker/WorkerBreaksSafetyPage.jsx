import React, { useCallback, useEffect, useState } from "react";
import { ThermometerSnowflake, Coffee } from "lucide-react";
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
      const res = await api.logBreak({ worker_id: worker?.id, log_type: logType, duration_minutes: 15, notes: "Logged via worker portal" });
      setMsg(`Logged ${logType.replace("_", " ")}. Current continuous exposure: ${res.current_exposure_min} min.`);
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-white flex items-center gap-2">
        <ThermometerSnowflake className="h-5 w-5 text-sky-400" /> Exposure &amp; Warming Break Schedule
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{msg}</div>}

      {worker && (
        <div className="frost-card rounded-2xl p-4 space-y-3 text-xs">
          <div className="flex justify-between">
            <span className="text-slate-300">Continuous Cold Exposure</span>
            <span className="font-mono font-bold text-white">{worker.current_exposure_min} / {worker.max_continuous_exposure_min} min</span>
          </div>
          <div className="h-2.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full bg-sky-400 transition-all"
              style={{ width: `${Math.min(100, (worker.current_exposure_min / Math.max(1, worker.max_continuous_exposure_min)) * 100)}%` }}
            />
          </div>
          <div className="flex flex-wrap gap-2 pt-1">
            <button
              type="button"
              onClick={() => logBreak("warming_break")}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 font-semibold text-slate-950 hover:bg-emerald-400"
            >
              <Coffee className="h-4 w-4" /> Log 15m Warming Break
            </button>
            <button
              type="button"
              onClick={() => logBreak("hydration_break")}
              className="rounded-xl border border-sky-500/40 bg-sky-500/15 px-4 py-2 font-semibold text-sky-200"
            >
              Log Warm Hydration Break
            </button>
          </div>
        </div>
      )}

      <div className="frost-card rounded-2xl p-4 space-y-2 text-xs">
        <h2 className="text-sm font-bold text-white">Winter Safety Precautions (EN / Hinglish)</h2>
        {risk?.recommendations?.map((r, idx) => (
          <p key={idx} className="text-slate-300">• {r}</p>
        ))}
        <p className="text-sky-200 pt-1">
          • Hinglish Tip: Har {worker?.max_continuous_exposure_min || 60} min baad heated shelter mein {worker?.min_rest_minutes || 15} min warm-up break lein aur garam pani piyen. Agar haath ya pair sunn lagein toh turant supervisor ko batayein.
        </p>
      </div>
    </div>
  );
}
