import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, ShieldAlert, Thermometer, Users, ClipboardCheck, Zap } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { DataSourceBadge, OperationalCycleBar, RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage } from "../../utils/formatters";

export function OverviewPage() {
  const { selectedSiteId, sites, reloadSites } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [weatherInfo, setWeatherInfo] = useState(null);
  const [workers, setWorkers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [report, setReport] = useState(null);
  const [busyAction, setBusyAction] = useState("");

  const activeSite = sites.find((s) => s.id === selectedSiteId);

  const loadData = useCallback(async () => {
    if (!selectedSiteId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [wRes, wrkList, tskList, rep] = await Promise.all([
        api.getWeather(selectedSiteId),
        api.listWorkers(selectedSiteId),
        api.listTasks(selectedSiteId),
        api.getReportSummary(selectedSiteId),
      ]);
      setWeatherInfo(wRes);
      setWorkers(wrkList);
      setTasks(tskList);
      setReport(rep);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleReassess = async () => {
    if (!selectedSiteId) return;
    setBusyAction("assess");
    setError("");
    try {
      await api.assessSiteRisk(selectedSiteId);
      await reloadSites();
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusyAction("");
    }
  };

  if (!selectedSiteId) {
    return (
      <div className="frost-card rounded-2xl p-8 text-center">
        <h2 className="text-lg font-bold text-white">No Work Sites Configured</h2>
        <p className="mt-2 text-sm text-slate-400">Create your first winter construction or logistics site to begin monitoring.</p>
        <Link to="/manager/sites-tasks" className="mt-4 inline-block rounded-xl bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950">
          Create Work Site
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <OperationalCycleBar activeStep={activeSite?.protection_mode_active ? "PROTECT" : "OBSERVE"} />

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">{activeSite?.name || "Operations Overview"}</h1>
          <p className="text-xs text-slate-400">
            {activeSite?.city} • Elevation {activeSite?.elevation_m}m • Industry: {activeSite?.industry_type}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busyAction === "assess"}
            onClick={handleReassess}
            className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            <Zap className="h-4 w-4" />
            {busyAction === "assess" ? "Reassessing..." : "Run Risk & Protection Check"}
          </button>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-arctic-900 px-3 py-2 text-xs text-slate-200 hover:border-sky-400"
          >
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="frost-card h-28 rounded-2xl animate-pulse bg-arctic-900/70" />
          ))}
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="frost-card rounded-2xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Live Site Risk</span>
              <Thermometer className="h-4 w-4 text-sky-400" />
            </div>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-3xl font-bold text-white">
                {activeSite?.latest_risk_score?.toFixed(0) ?? "0"}
                <span className="text-sm text-slate-400">/100</span>
              </span>
              <RiskBadge band={activeSite?.latest_risk_band} />
            </div>
            <div className="mt-2 text-xs text-slate-400">
              Wind chill: <strong className="text-slate-200">{weatherInfo?.weather?.wind_chill_c ?? "--"}°C</strong>
            </div>
          </div>

          <div className="frost-card rounded-2xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Weather Telemetry</span>
              <DataSourceBadge source={weatherInfo?.data_source || "demo"} />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">
              {weatherInfo?.weather?.temperature_c ?? "--"}°C
            </div>
            <div className="mt-1 text-xs text-slate-400">
              Vis: {weatherInfo?.weather?.visibility_m ?? "--"} m • Wind: {weatherInfo?.weather?.wind_speed_kmh ?? "--"} km/h
            </div>
          </div>

          <div className="frost-card rounded-2xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Workforce &amp; PPE</span>
              <Users className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">
              {workers.filter((w) => w.ppe_compliance_status === "verified").length}/{workers.length}
              <span className="ml-1.5 text-xs font-normal text-slate-400">PPE Verified</span>
            </div>
            <div className="mt-1 text-xs text-slate-400">
              {workers.filter((w) => w.protection_restricted).length} restricted • {workers.filter((w) => w.is_available_today).length} available
            </div>
          </div>

          <div className="frost-card rounded-2xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Tasks &amp; Alerts</span>
              <ShieldAlert className="h-4 w-4 text-amber-400" />
            </div>
            <div className="mt-2 text-2xl font-bold text-white">
              {tasks.filter((t) => !t.is_safety_restricted).length}/{tasks.length}
              <span className="ml-1.5 text-xs font-normal text-slate-400">Safe Tasks</span>
            </div>
            <div className="mt-1 text-xs text-slate-400">
              {report?.unacknowledged_alerts ?? 0} open alerts • {report?.open_incidents ?? 0} open incidents
            </div>
          </div>
        </div>
      )}

      {report && (
        <div className="grid lg:grid-cols-2 gap-4">
          <div className="frost-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <ClipboardCheck className="h-4 w-4 text-sky-400" />
                Latest OR-Tools Optimization Summary
              </h2>
              <Link to="/manager/optimization" className="text-xs text-sky-400 hover:underline">
                Open Optimizer →
              </Link>
            </div>
            {report.latest_optimization?.schedule_id ? (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                  <div className="text-slate-400">Solver</div>
                  <div className="mt-1 font-mono font-bold text-sky-300">{report.latest_optimization.solver_status}</div>
                </div>
                <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                  <div className="text-slate-400">Status</div>
                  <div className="mt-1 font-semibold uppercase text-emerald-300">{report.latest_optimization.status}</div>
                </div>
                <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                  <div className="text-slate-400">Risk Reduction</div>
                  <div className="mt-1 font-bold text-emerald-400">-{report.latest_optimization.risk_reduction_pct}%</div>
                </div>
                <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                  <div className="text-slate-400">Utilization</div>
                  <div className="mt-1 font-bold text-white">{report.latest_optimization.utilization_pct}%</div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">No schedule optimized yet for this site.</p>
            )}
          </div>

          <div className="frost-card rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-bold text-white">Quick Operational Workflows</h2>
            <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
              <Link to="/manager/weather" className="rounded-xl border border-slate-700 bg-arctic-950 p-3 hover:border-sky-400">
                <div className="font-semibold text-white">Weather &amp; Deterioration Sim</div>
                <div className="text-slate-400 mt-0.5">Live Open-Meteo + simulate cold/fog</div>
              </Link>
              <Link to="/manager/risk" className="rounded-xl border border-slate-700 bg-arctic-950 p-3 hover:border-sky-400">
                <div className="font-semibold text-white">Risk Heatmap &amp; ML Metrics</div>
                <div className="text-slate-400 mt-0.5">Deterministic vs Random Forest</div>
              </Link>
              <Link to="/manager/protection" className="rounded-xl border border-slate-700 bg-arctic-950 p-3 hover:border-sky-400">
                <div className="font-semibold text-white">Protection Mode &amp; Clearance</div>
                <div className="text-slate-400 mt-0.5">Inspect PPE &amp; safety stops</div>
              </Link>
              <Link to="/manager/copilot" className="rounded-xl border border-slate-700 bg-arctic-950 p-3 hover:border-sky-400">
                <div className="font-semibold text-white">Manager Voice Copilot</div>
                <div className="text-slate-400 mt-0.5">EN / Hindi / Hinglish Q&amp;A</div>
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
