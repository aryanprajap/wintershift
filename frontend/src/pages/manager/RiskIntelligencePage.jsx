import React, { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw, CalendarCheck } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, LineChart, Line } from "recharts";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage, formatTimeWindow } from "../../utils/formatters";

function buildWorkerReason(worker, assessment) {
  const reasons = [];
  const hazards = assessment?.factor_breakdown_json?.hazards || [];
  if (worker) {
    if (worker.ppe_compliance_status !== "verified") {
      reasons.push("Missing gear");
    }
    const ratio = worker.current_exposure_min / Math.max(1, worker.max_continuous_exposure_min);
    if (ratio >= 0.8) {
      reasons.push(`Near cold limit (${worker.current_exposure_min}/${worker.max_continuous_exposure_min}m)`);
    } else if (ratio >= 0.5) {
      reasons.push(`Moderate exposure (${worker.current_exposure_min}/${worker.max_continuous_exposure_min}m)`);
    }
    if (worker.cold_tolerance_level === "low") {
      reasons.push("Lower cold tolerance");
    }
  }
  hazards.slice(0, 2).forEach((h) => {
    if (!reasons.some((r) => r.toLowerCase() === String(h).toLowerCase())) {
      reasons.push(String(h).replace(/_/g, " "));
    }
  });
  return reasons.length > 0 ? reasons : ["Within safe limits"];
}

export function RiskIntelligencePage() {
  const { selectedSiteId, reloadSites } = useAuth();
  const [riskData, setRiskData] = useState(null);
  const [trends, setTrends] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [latest, tr, wrk, tsk, sc] = await Promise.all([
        api.getLatestSiteRisk(selectedSiteId),
        api.getRiskTrends(selectedSiteId),
        api.listWorkers(selectedSiteId),
        api.listTasks(selectedSiteId),
        api.listSiteSchedules(selectedSiteId),
      ]);
      setRiskData(latest);
      setTrends(tr);
      setWorkers(wrk);
      setTasks(tsk);
      setSchedules(sc);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleAssess = async () => {
    setBusy(true);
    setError("");
    try {
      await api.assessSiteRisk(selectedSiteId);
      await reloadSites();
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const workerMap = Object.fromEntries(workers.map((w) => [w.id, w]));
  const taskMap = Object.fromEntries(tasks.map((t) => [t.id, t]));
  const workerAssessmentMap = Object.fromEntries(
    (riskData?.worker_assessments || []).map((item) => [item.assessment.worker_id, item.assessment])
  );

  // Pick latest approved schedule or latest draft
  const activeSchedule =
    schedules.find((s) => s.status === "approved") ||
    schedules.find((s) => s.status === "draft") ||
    schedules[0];
  const dayAssignments = (activeSchedule?.assignments || []).filter((a) => a.worker_id && a.assignment_type === "task");

  const factorObj = riskData?.site_assessment?.factor_breakdown_json?.factors || {};
  const factorChart = Object.entries(factorObj).map(([k, v]) => ({
    name: k.replace(/_/g, " "),
    score: Number(v),
  }));
  const trendChart = trends.map((t, idx) => ({ step: `#${idx + 1}`, score: t.deterministic_score }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <Activity className="h-5 w-5 text-frost-500" /> Risk Overview
          </h1>
          <p className="text-xs text-ink-muted">Today's crew schedule and the clear reasons behind each risk score.</p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={handleAssess}
          className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
          {busy ? "Updating..." : "Update Risk Check"}
        </button>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}

      {/* Today's Scheduled Workers Dashboard */}
      <div className="frost-card rounded-2xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink flex items-center gap-2">
            <CalendarCheck className="h-4 w-4 text-frost-500" /> Today's Scheduled Workers
          </h2>
          {activeSchedule && (
            <span className="rounded-full bg-pastel-ice border border-frost-200 px-2.5 py-0.5 text-[11px] font-medium capitalize text-frost-600">
              {activeSchedule.status} plan
            </span>
          )}
        </div>

        {dayAssignments.length === 0 ? (
          <p className="text-xs text-ink-muted py-4 text-center">
            No shifts scheduled yet. Create one in Smart Schedule.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-mist-200 text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">Worker</th>
                  <th className="py-2 pr-3 font-medium">Assigned Task</th>
                  <th className="py-2 pr-3 font-medium">Time Window</th>
                  <th className="py-2 pr-3 font-medium">Setting</th>
                  <th className="py-2 pr-3 font-medium">PPE</th>
                  <th className="py-2 pr-3 font-medium">Risk</th>
                  <th className="py-2 font-medium">Key Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mist-100">
                {dayAssignments.map((a) => {
                  const w = workerMap[a.worker_id];
                  const t = taskMap[a.task_id];
                  const ra = workerAssessmentMap[a.worker_id];
                  const reasons = buildWorkerReason(w, ra);
                  const band =
                    a.risk_score_at_assignment >= 75
                      ? "critical"
                      : a.risk_score_at_assignment >= 50
                      ? "high"
                      : a.risk_score_at_assignment >= 25
                      ? "moderate"
                      : "low";
                  return (
                    <tr key={a.id}>
                      <td className="py-2.5 pr-3 font-semibold text-ink">{w?.full_name || `Worker #${a.worker_id}`}</td>
                      <td className="py-2.5 pr-3 text-ink-secondary">{t?.title || "Scheduled Task"}</td>
                      <td className="py-2.5 pr-3 tabular-nums font-medium text-ink">
                        {formatTimeWindow(a.start_hour, a.end_hour)}
                      </td>
                      <td className="py-2.5 pr-3 capitalize text-ink-secondary">{t?.outdoor_exposure_level || "outdoor"}</td>
                      <td className="py-2.5 pr-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            w?.ppe_compliance_status === "verified"
                              ? "bg-[#E8F5EE] text-[#2B6B4D]"
                              : "bg-[#FCE8EC] text-[#963042]"
                          }`}
                        >
                          {w?.ppe_compliance_status === "verified" ? "Verified" : "Check PPE"}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3">
                        <RiskBadge band={ra?.risk_band || band} score={ra?.deterministic_score ?? a.risk_score_at_assignment} />
                      </td>
                      <td className="py-2.5 text-ink-secondary">{reasons.join(" · ")}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Reason-Based Worker Risk Breakdown + Task Breakdown */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink">Why Each Worker Has Their Score</h2>
          {riskData?.worker_assessments?.length ? (
            <div className="space-y-2.5">
              {riskData.worker_assessments.map((item) => {
                const w = workerMap[item.assessment.worker_id];
                const reasons = buildWorkerReason(w, item.assessment);
                return (
                  <div key={item.assessment.id} className="frost-surface rounded-xl p-3.5 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <span className="text-xs font-semibold text-ink">{item.worker_name}</span>
                        <span className="ml-2 text-[11px] text-ink-muted">{w?.role_title || ""}</span>
                      </div>
                      <RiskBadge band={item.assessment.risk_band} score={item.assessment.deterministic_score} />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {reasons.map((r) => (
                        <span
                          key={r}
                          className="rounded-full bg-white border border-mist-200 px-2.5 py-0.5 text-[11px] text-ink-secondary"
                        >
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-ink-muted">Tap "Update Risk Check" to calculate worker risk drivers.</p>
          )}
        </div>

        <div className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink">Task Exposure &amp; Risk</h2>
          {riskData?.task_assessments?.length ? (
            <div className="space-y-2.5">
              {riskData.task_assessments.map((item) => {
                const t = taskMap[item.assessment.task_id];
                return (
                  <div key={item.assessment.id} className="frost-surface flex items-center justify-between gap-3 rounded-xl px-3.5 py-3 text-xs">
                    <div>
                      <div className="font-semibold text-ink">{item.task_title}</div>
                      <div className="text-[11px] text-ink-muted capitalize">
                        {item.outdoor_exposure_level} exposure
                        {t?.machinery_involved ? " · Machinery" : ""}
                      </div>
                    </div>
                    <RiskBadge band={item.assessment.risk_band} score={item.assessment.deterministic_score} />
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-ink-muted">Tap "Update Risk Check" to evaluate tasks.</p>
          )}
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-ink">Main Risk Drivers (Site)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={factorChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5ECF5" />
                <XAxis dataKey="name" stroke="#7B889B" fontSize={10} />
                <YAxis stroke="#7B889B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E3E9F2", borderRadius: 12 }} />
                <Bar dataKey="score" fill="#6C90C2" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-ink">Risk Trend Over Time</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5ECF5" />
                <XAxis dataKey="step" stroke="#7B889B" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#7B889B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E3E9F2", borderRadius: 12 }} />
                <Line type="monotone" dataKey="score" stroke="#CC6E38" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
