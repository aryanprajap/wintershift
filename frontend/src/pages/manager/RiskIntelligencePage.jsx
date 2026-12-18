import React, { useCallback, useEffect, useState } from "react";
import { Activity, Cpu, RefreshCw } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, LineChart, Line } from "recharts";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage } from "../../utils/formatters";

export function RiskIntelligencePage() {
  const { selectedSiteId, reloadSites } = useAuth();
  const [riskData, setRiskData] = useState(null);
  const [trends, setTrends] = useState([]);
  const [mlInfo, setMlInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [latest, tr, ml] = await Promise.all([
        api.getLatestSiteRisk(selectedSiteId),
        api.getRiskTrends(selectedSiteId),
        api.getMlInfo(),
      ]);
      setRiskData(latest);
      setTrends(tr);
      setMlInfo(ml);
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

  const handleRetrain = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await api.retrainMl();
      setMlInfo(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const factorObj = riskData?.site_assessment?.factor_breakdown_json?.factors || {};
  const factorChart = Object.entries(factorObj).map(([k, v]) => ({ name: k.replace(/_/g, " "), score: v }));
  const trendChart = trends.map((t, idx) => ({ step: `#${idx + 1}`, score: t.deterministic_score }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Activity className="h-5 w-5 text-sky-400" /> Predictive Winter-Risk Intelligence &amp; ML
          </h1>
          <p className="text-xs text-slate-400">
            Explainable deterministic risk scoring (0-100) + Experimental Random Forest comparison.
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" disabled={busy} onClick={handleAssess} className="rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400">
            {busy ? "Computing..." : "Run Assessment"}
          </button>
          <button type="button" disabled={busy} onClick={handleRetrain} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-arctic-900 px-3.5 py-2 text-xs text-slate-200 hover:border-sky-400">
            <RefreshCw className="h-3.5 w-3.5" /> Retrain RF Model
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}

      {/* Worker & Task Risk Heatmap Cards */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-white">Worker Risk Heatmap</h2>
          {riskData?.worker_assessments?.length ? (
            <div className="grid sm:grid-cols-2 gap-2.5">
              {riskData.worker_assessments.map((item) => (
                <div key={item.assessment.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white">{item.worker_name}</span>
                    <RiskBadge band={item.assessment.risk_band} score={item.assessment.deterministic_score} />
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">
                    Exp ML Band: <span className="font-mono text-sky-300">{item.assessment.ml_predicted_band}</span> ({((item.assessment.ml_confidence || 0) * 100).toFixed(0)}%)
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Click "Run Assessment" to generate worker risk heatmap.</p>
          )}
        </div>

        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-white">Task Risk Breakdown</h2>
          {riskData?.task_assessments?.length ? (
            <div className="space-y-2">
              {riskData.task_assessments.map((item) => (
                <div key={item.assessment.id} className="flex items-center justify-between rounded-xl border border-slate-800 bg-arctic-950 px-3 py-2.5 text-xs">
                  <div>
                    <div className="font-semibold text-white">{item.task_title}</div>
                    <div className="text-[11px] text-slate-400">Exposure: {item.outdoor_exposure_level}</div>
                  </div>
                  <RiskBadge band={item.assessment.risk_band} score={item.assessment.deterministic_score} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Click "Run Assessment" to evaluate all tasks.</p>
          )}
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-white">Explainable Factor Contribution (Site)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={factorChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="name" stroke="#94A3B8" fontSize={10} />
                <YAxis stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#334155" }} />
                <Bar dataKey="score" fill="#38BDF8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="frost-card rounded-2xl p-5">
          <h2 className="mb-3 text-sm font-bold text-white">Site Risk Trend</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="step" stroke="#94A3B8" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#334155" }} />
                <Line type="monotone" dataKey="score" stroke="#F97316" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* ML Transparency Card */}
      {mlInfo?.model && (
        <div className="frost-card rounded-2xl p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Cpu className="h-4 w-4 text-sky-400" />
              Experimental Random Forest Model ({mlInfo.model.model_version})
            </h2>
            <span className="rounded bg-amber-500/15 border border-amber-500/40 px-2.5 py-0.5 text-[11px] text-amber-200">
              SYNTHETIC TRAINING DATA ONLY
            </span>
          </div>
          <p className="text-xs text-slate-300">{mlInfo.synthetic_data_notice}</p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Precision (Weighted)</div>
              <div className="mt-1 font-mono text-lg font-bold text-sky-300">{(mlInfo.model.precision_score * 100).toFixed(1)}%</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Recall (Weighted)</div>
              <div className="mt-1 font-mono text-lg font-bold text-sky-300">{(mlInfo.model.recall_score * 100).toFixed(1)}%</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">F1 Score</div>
              <div className="mt-1 font-mono text-lg font-bold text-emerald-300">{(mlInfo.model.f1_score * 100).toFixed(1)}%</div>
            </div>
            <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
              <div className="text-slate-400">Synthetic Samples</div>
              <div className="mt-1 font-mono text-lg font-bold text-white">{mlInfo.model.sample_count}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
