import React, { useCallback, useEffect, useState } from "react";
import { CalendarClock, CheckCircle2, XCircle, Sparkles } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimeWindow } from "../../utils/formatters";

function friendlyPlanStatus(raw) {
  if (raw === "OPTIMAL") return { label: "Best Fit", cls: "bg-[#E8F5EE] text-[#2B6B4D] border-[#BFE2CF]" };
  if (raw === "FEASIBLE") return { label: "Ready", cls: "bg-pastel-ice text-frost-600 border-frost-200" };
  return { label: "Needs Review", cls: "bg-[#FEF6E4] text-[#8A5E14] border-[#F4DEAB]" };
}

function friendlyType(type) {
  if (type === "task") return { label: "Task", cls: "bg-pastel-ice text-frost-600" };
  if (type === "warming_break") return { label: "Break", cls: "bg-[#E8F5EE] text-[#2B6B4D]" };
  return { label: "Paused", cls: "bg-[#FEF6E4] text-[#8A5E14]" };
}

export function OptimizationPage() {
  const { selectedSiteId } = useAuth();
  const [schedules, setSchedules] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [shiftStart, setShiftStart] = useState(7);
  const [shiftEnd, setShiftEnd] = useState(17);
  const [approvalNote, setApprovalNote] = useState("");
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

  const handleGenerate = async () => {
    setBusy(true);
    setError("");
    setFeedback("");
    try {
      const res = await api.runOptimization(selectedSiteId, {
        shift_start_hour: Number(shiftStart),
        shift_end_hour: Number(shiftEnd),
        timeout_seconds: 5.0,
      });
      setFeedback(res.explanation_summary);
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
        await api.approveSchedule(id, approvalNote || "Approved for today's shift.");
        setFeedback("Schedule approved and shared with workers.");
        setApprovalNote("");
      } else {
        await api.rejectSchedule(id, approvalNote || "Needs adjustment.");
        setFeedback("Schedule marked as declined.");
        setApprovalNote("");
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

  const taskAssignments = latest ? latest.assignments.filter((a) => a.assignment_type === "task") : [];
  const uniqueScheduledTasks = new Set(taskAssignments.map((a) => a.task_id).filter(Boolean)).size;
  const totalOpenTasks = tasks.filter((t) => t.status !== "completed").length || uniqueScheduledTasks;
  const productivityPct =
    latest?.diagnostics_json?.productivity_preserved_pct ??
    (totalOpenTasks > 0 ? Math.round((uniqueScheduledTasks / totalOpenTasks) * 100) : 100);
  const badge = latest ? friendlyPlanStatus(latest.solver_status) : null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-frost-500" /> Smart Schedule
          </h1>
          <p className="text-xs text-ink-muted">Build the safest shift plan while keeping today's work moving.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-xl border border-mist-200 bg-white px-2.5 py-1.5 text-xs">
            <span className="text-ink-muted">Shift:</span>
            <select
              value={shiftStart}
              onChange={(e) => setShiftStart(Number(e.target.value))}
              className="font-semibold text-ink focus:outline-none bg-transparent"
            >
              {[6, 7, 8, 9].map((h) => (
                <option key={h} value={h}>{h}:00 AM</option>
              ))}
            </select>
            <span className="text-ink-muted">to</span>
            <select
              value={shiftEnd}
              onChange={(e) => setShiftEnd(Number(e.target.value))}
              className="font-semibold text-ink focus:outline-none bg-transparent"
            >
              {[15, 16, 17, 18, 19].map((h) => (
                <option key={h} value={h}>{h - 12}:00 PM</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={handleGenerate}
            className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {busy ? "Building..." : "Generate Best Schedule"}
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {feedback && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{feedback}</div>}

      {latest && (
        <div className="frost-card rounded-2xl p-5 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badge.cls}`}>
                  {badge.label}
                </span>
                <span className="rounded-full bg-mist-100 px-2.5 py-0.5 text-[11px] font-medium capitalize text-ink-secondary">
                  {latest.status}
                </span>
              </div>
              <p className="text-sm text-ink">{latest.explanation_summary}</p>
            </div>

            {latest.status === "draft" && (
              <div className="flex flex-wrap items-center gap-2">
                <input
                  value={approvalNote}
                  onChange={(e) => setApprovalNote(e.target.value)}
                  placeholder="Optional note to crew..."
                  className="frost-input px-3 py-1.5 text-xs w-48"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleAction(latest.id, "approve")}
                  className="inline-flex items-center gap-1 rounded-xl bg-[#3D8B68] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#317254]"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Share
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleAction(latest.id, "reject")}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] px-3 py-1.5 text-xs font-semibold text-[#963042]"
                >
                  <XCircle className="h-3.5 w-3.5" /> Decline
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="frost-surface rounded-xl p-3.5">
              <div className="text-ink-muted">Tasks Covered</div>
              <div className="mt-1 text-xl font-bold tabular-nums text-ink">
                {uniqueScheduledTasks} <span className="text-xs font-normal text-ink-muted">of {totalOpenTasks}</span>
              </div>
            </div>
            <div className="frost-surface rounded-xl p-3.5">
              <div className="text-ink-muted">Productivity Kept</div>
              <div className="mt-1 text-xl font-bold tabular-nums text-[#2B6B4D]">{productivityPct}%</div>
            </div>
            <div className="frost-surface rounded-xl p-3.5">
              <div className="text-ink-muted">Risk Lowered</div>
              <div className="mt-1 text-xl font-bold tabular-nums text-frost-600">-{latest.risk_reduction_pct}%</div>
            </div>
            <div className="frost-surface rounded-xl p-3.5">
              <div className="text-ink-muted">Avg Risk Score</div>
              <div className="mt-1 text-xl font-bold tabular-nums text-ink">
                <span className="text-sm text-ink-muted line-through mr-1">{latest.baseline_avg_risk}</span>
                {latest.optimized_avg_risk}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-mist-200 text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">Type</th>
                  <th className="py-2 pr-3 font-medium">Worker</th>
                  <th className="py-2 pr-3 font-medium">Task / Break</th>
                  <th className="py-2 pr-3 font-medium">Time Period</th>
                  <th className="py-2 font-medium">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mist-100">
                {latest.assignments.map((a) => {
                  const tInfo = friendlyType(a.assignment_type);
                  return (
                    <tr key={a.id}>
                      <td className="py-2.5 pr-3">
                        <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${tInfo.cls}`}>
                          {tInfo.label}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-ink">
                        {a.worker_id ? workerMap[a.worker_id] || `Worker #${a.worker_id}` : "—"}
                      </td>
                      <td className="py-2.5 pr-3 text-ink-secondary">
                        {a.task_id ? taskMap[a.task_id] || `Task #${a.task_id}` : "Warming Shelter Break"}
                      </td>
                      <td className="py-2.5 pr-3 tabular-nums font-medium text-ink whitespace-nowrap">
                        {formatTimeWindow(a.start_hour, a.end_hour)}
                      </td>
                      <td className="py-2.5 text-ink-muted">{a.notes}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-ink">Recent Plans</h2>
        <div className="space-y-2 text-xs">
          {schedules.length === 0 ? (
            <p className="text-ink-muted">No plans yet.</p>
          ) : (
            schedules.map((s) => (
              <div key={s.id} className="frost-surface flex flex-wrap items-center justify-between gap-2 rounded-xl px-3.5 py-2.5">
                <div className="text-ink-secondary">
                  <strong className="text-ink">Plan #{s.id}</strong> · Risk {s.baseline_avg_risk} →{" "}
                  <strong className="text-[#2B6B4D]">{s.optimized_avg_risk}</strong>
                </div>
                <span className="rounded-full bg-white border border-mist-200 px-2.5 py-0.5 text-[11px] font-medium capitalize text-ink-secondary">
                  {s.status}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
