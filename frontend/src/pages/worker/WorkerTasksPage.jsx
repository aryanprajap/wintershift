import React, { useCallback, useEffect, useState } from "react";
import { ClipboardList, CheckCircle2 } from "lucide-react";
import { api } from "../../services/api";
import { extractErrorMessage, formatHour } from "../../utils/formatters";

export function WorkerTasksPage() {
  const [schedule, setSchedule] = useState(null);
  const [error, setError] = useState("");

  const loadSchedule = useCallback(async () => {
    setError("");
    try {
      setSchedule(await api.getMySchedule());
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    loadSchedule();
  }, [loadSchedule]);

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-white flex items-center gap-2">
        <ClipboardList className="h-5 w-5 text-sky-400" /> Assigned Tasks &amp; Daily Schedule
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {!schedule?.assignments?.length ? (
        <div className="frost-card rounded-2xl p-6 text-center text-xs text-slate-400">
          No active tasks or warming breaks scheduled yet.
        </div>
      ) : (
        <div className="space-y-3">
          {schedule.assignments.map((a) => (
            <div key={a.id} className="frost-card rounded-2xl p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-sky-300">{formatHour(a.start_hour)} – {formatHour(a.end_hour)}</span>
                <span className={`rounded px-2 py-0.5 uppercase font-semibold ${a.assignment_type === "warming_break" ? "bg-emerald-500/20 text-emerald-300" : "bg-sky-500/20 text-sky-300"}`}>
                  {a.assignment_type}
                </span>
              </div>
              <div className="text-sm font-bold text-white">{a.task_title}</div>
              <p className="text-slate-300">{a.task_description}</p>
              {a.required_ppe?.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {a.required_ppe.map((p) => (
                    <span key={p} className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-amber-200">{p}</span>
                  ))}
                </div>
              )}
              <div className="pt-1">
                {a.acknowledged_by_worker ? (
                  <span className="inline-flex items-center gap-1 text-emerald-300 font-semibold"><CheckCircle2 className="h-4 w-4" /> Acknowledged</span>
                ) : (
                  <button
                    type="button"
                    onClick={() => api.acknowledgeAssignment(a.id).then(loadSchedule)}
                    className="rounded-xl bg-sky-500 px-3.5 py-1.5 font-semibold text-slate-950"
                  >
                    Acknowledge Assignment
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
