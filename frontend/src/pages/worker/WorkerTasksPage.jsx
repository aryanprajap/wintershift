import React, { useCallback, useEffect, useState } from "react";
import { ClipboardList, CheckCircle2 } from "lucide-react";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimeWindow } from "../../utils/formatters";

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
      <div>
        <h1 className="text-lg font-bold text-ink flex items-center gap-2">
          <ClipboardList className="h-5 w-5 text-frost-500" /> Today's Tasks
        </h1>
        {schedule?.manager_name && (
          <p className="text-xs text-ink-muted">Manager: {schedule.manager_name}</p>
        )}
      </div>
      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {!schedule?.assignments?.length ? (
        <div className="frost-card rounded-2xl p-6 text-center text-xs text-ink-muted">
          No tasks or breaks scheduled yet.
        </div>
      ) : (
        <div className="space-y-3">
          {schedule.assignments.map((a) => (
            <div key={a.id} className="frost-card rounded-2xl p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-frost-600 tabular-nums">
                  {formatTimeWindow(a.start_hour, a.end_hour)}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                    a.assignment_type === "warming_break"
                      ? "bg-[#E8F5EE] text-[#2B6B4D]"
                      : "bg-pastel-ice text-frost-600"
                  }`}
                >
                  {a.assignment_type === "warming_break" ? "Warming Break" : "Work Task"}
                </span>
              </div>
              <div className="text-sm font-bold text-ink">{a.task_title}</div>
              {a.task_description && <p className="text-ink-secondary">{a.task_description}</p>}
              {a.required_ppe?.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {a.required_ppe.map((p) => (
                    <span key={p} className="rounded-full bg-[#FEF6E4] border border-[#F4DEAB] px-2.5 py-0.5 text-[10px] font-medium text-[#8A5E14]">
                      {p.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              )}
              <div className="pt-1">
                {a.acknowledged_by_worker ? (
                  <span className="inline-flex items-center gap-1 text-[#2B6B4D] font-semibold">
                    <CheckCircle2 className="h-4 w-4" /> Confirmed
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => api.acknowledgeAssignment(a.id).then(loadSchedule)}
                    className="rounded-xl bg-frost-500 px-3.5 py-1.5 font-semibold text-white hover:bg-frost-600"
                  >
                    Confirm Task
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
