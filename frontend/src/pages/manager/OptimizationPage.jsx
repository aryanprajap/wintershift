import React, { useCallback, useEffect, useState } from "react";
import { CalendarCog, CheckCircle2, XCircle, Play } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatHour } from "../../utils/formatters";

export function OptimizationPage() {
  const { selectedSiteId } = useAuth();
  const [schedules, setSchedules] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const loadData = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [sc, wrk, tsk] = await Promise.all([
        api.listSiteSchedules(selectedSiteId),
        api.listWorkers(selectedSiteId),
        api.listTasks(selectedSiteId),
      ]);
      setSchedules(sc);
      setWorkers(wrk);
      setTasks(tsk);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRunOptimizer = async () => {
    setBusy(true);
    setError("");
    setFeedback("");
    try {
      const res = await api.runOptimization(selectedSiteId, { shift_start_hour: 7, shift_end_hour: 17, timeout_seconds: 5.0 });
      setFeedback(`Solver completed (${res.solver_status}): ${res.explanation_summary}`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleAction = async (id, action) => {
    setBusy(true);
    setError("");
    setFeedback("");
    try {
      if (action === "approve") {
        await api.approveSchedule(id, "Approved after safety revalidation");
        setFeedback(`Schedule #${id} approved and activated.`);
      } else {
        await api.rejectSchedule(id, "Rejected by manager");
        setFeedback(`Schedule #${id} rejected.`);
      }
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const latest = schedules[0];
  const workerMap = Object.fromEntries(workers.map((w) => [w.id, w.full_name]));
  const taskMap = Object.fromEntries(tasks.map((t) => [t.id, t.title]));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <CalendarCog className="h-5 w-5 text-sky-400" /> Google OR-Tools Workforce Optimization
          </h1>
          <p className="text-xs text-slate-400">
            CP-SAT constraint solver balancing weather windows, skills, PPE, exposure caps, breaks, and fairness.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={handleRunOptimizer}
          className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {busy ? "Solving CP-SAT..." : "Run CP-SAT Optimization"}
        </button>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {feedback && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{feedback}</div>}

      {latest && (
        <div className="frost-card rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs text-slate-400">Latest Schedule #{latest.id} • Solver: <strong className="text-sky-300">{latest.solver_status}</strong></div>
              <p className="mt-1 text-sm text-white">{latest.explanation_summary}</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded-full border border-slate-700 px-3 py-1 text-xs font-semibold uppercase text-white">
                {latest.status}
              </span>
              {latest.status === "draft" && (
                <>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleAction(latest.id, "approve")}
                    className="inline-flex items-center gap-1 rounded-xl bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleAction(latest.id, "reject")}
                    className="inline-flex items-center gap-1 rounded-xl border border-rose-500/50 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                </>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Baseline Avg Risk</div>
              <div className="mt-1 font-mono text-lg font-bold text-rose-300">{latest.baseline_avg_risk}</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Optimized Avg Risk</div>
              <div className="mt-1 font-mono text-lg font-bold text-emerald-300">{latest.optimized_avg_risk}</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Estimated Risk Reduction</div>
              <div className="mt-1 font-mono text-lg font-bold text-sky-300">-{latest.risk_reduction_pct}%</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Workforce Utilization</div>
              <div className="mt-1 font-mono text-lg font-bold text-white">{latest.utilization_pct}%</div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Worker</th>
                  <th className="py-2 pr-3">Task / Action</th>
                  <th className="py-2 pr-3">Window</th>
                  <th className="py-2 pr-3">Risk</th>
                  <th className="py-2">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {latest.assignments.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-3">
                      <span
                        className={`rounded px-2 py-0.5 font-mono text-[10px] uppercase ${
                          a.assignment_type === "task"
                            ? "bg-sky-500/20 text-sky-300"
                            : a.assignment_type === "warming_break"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : "bg-amber-500/20 text-amber-300"
                        }`}
                      >
                        {a.assignment_type}
                      </span>
                    </td>
                    <td className="py-2 pr-3 font-medium text-white">{a.worker_id ? workerMap[a.worker_id] || `Worker #${a.worker_id}` : "—"}</td>
                    <td className="py-2 pr-3 text-slate-200">{a.task_id ? taskMap[a.task_id] || `Task #${a.task_id}` : "Warming Shelter Break"}</td>
                    <td className="py-2 pr-3 font-mono">{formatHour(a.start_hour)} – {formatHour(a.end_hour)}</td>
                    <td className="py-2 pr-3 font-mono">{a.risk_score_at_assignment}</td>
                    <td className="py-2 text-slate-400">{a.notes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Schedule History */}
      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-white">Schedule History</h2>
        <div className="space-y-2 text-xs">
          {schedules.map((s) => (
            <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-arctic-950 px-3 py-2">
              <div>
                <span className="font-mono text-sky-300">#{s.id}</span> • Solver: <strong>{s.solver_status}</strong> • Risk {s.baseline_avg_risk} → {s.optimized_avg_risk}
              </div>
              <span className="rounded bg-slate-800 px-2 py-0.5 uppercase text-slate-200">{s.status}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
