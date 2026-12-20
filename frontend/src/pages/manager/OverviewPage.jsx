import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, ShieldCheck, Thermometer, Users, CalendarClock, ArrowRight } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { DataSourceBadge, RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage } from "../../utils/formatters";

export function OverviewPage() {
  const { selectedSiteId, sites, reloadSites } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [weatherInfo, setWeatherInfo] = useState(null);
  const [workers, setWorkers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);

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
    setBusy(true);
    setError("");
    try {
      await api.assessSiteRisk(selectedSiteId);
      await reloadSites();
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!selectedSiteId) {
    return (
      <div className="frost-card rounded-2xl p-10 text-center">
        <h2 className="text-lg font-bold text-ink">No sites yet</h2>
        <p className="mt-1 text-sm text-ink-muted">Add your first work site to start monitoring.</p>
        <Link to="/manager/sites-tasks" className="mt-4 inline-block rounded-xl bg-frost-500 px-4 py-2 text-sm font-semibold text-white">
          Add Site
        </Link>
      </div>
    );
  }

  const ppeReady = workers.filter((w) => w.ppe_compliance_status === "verified").length;
  const safeTasks = tasks.filter((t) => !t.is_safety_restricted).length;

  return (
    <div className="space-y-5">
      {error && (
        <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">{activeSite?.name || "Overview"}</h1>
          <p className="text-xs text-ink-muted">
            {activeSite?.city} · {activeSite?.elevation_m}m elevation · {activeSite?.industry_type}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={handleReassess}
            className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600 disabled:opacity-50"
          >
            <ShieldCheck className="h-4 w-4" />
            {busy ? "Checking..." : "Check Safety Now"}
          </button>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-xl border border-mist-200 bg-white px-3 py-2 text-xs font-medium text-ink-secondary hover:bg-mist-100"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="frost-card h-28 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="frost-card rounded-2xl p-5">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Site Risk</span>
              <Thermometer className="h-4 w-4 text-frost-500" />
            </div>
            <div className="mt-2.5 flex items-baseline justify-between">
              <span className="text-3xl font-bold tabular-nums text-ink">
                {activeSite?.latest_risk_score?.toFixed(0) ?? "0"}
                <span className="text-sm font-normal text-ink-muted">/100</span>
              </span>
              <RiskBadge band={activeSite?.latest_risk_band} />
            </div>
            <div className="mt-2 text-xs text-ink-muted">
              Feels like <strong className="text-ink">{weatherInfo?.weather?.wind_chill_c ?? "--"}°C</strong>
            </div>
          </div>

          <div className="frost-card rounded-2xl p-5">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Weather</span>
              <DataSourceBadge source={weatherInfo?.data_source || "demo"} />
            </div>
            <div className="mt-2.5 text-3xl font-bold tabular-nums text-ink">
              {weatherInfo?.weather?.temperature_c ?? "--"}°C
            </div>
            <div className="mt-2 text-xs text-ink-muted">
              Wind {weatherInfo?.weather?.wind_speed_kmh ?? "--"} km/h · Vis {weatherInfo?.weather?.visibility_m ?? "--"} m
            </div>
          </div>

          <div className="frost-card rounded-2xl p-5">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Crew Gear Ready</span>
              <Users className="h-4 w-4 text-[#3D8B68]" />
            </div>
            <div className="mt-2.5 text-3xl font-bold tabular-nums text-ink">
              {ppeReady}
              <span className="text-sm font-normal text-ink-muted"> / {workers.length}</span>
            </div>
            <div className="mt-2 text-xs text-ink-muted">
              {workers.filter((w) => w.is_available_today).length} available today
            </div>
          </div>

          <div className="frost-card rounded-2xl p-5">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Safe Tasks</span>
              <CalendarClock className="h-4 w-4 text-[#C68B2C]" />
            </div>
            <div className="mt-2.5 text-3xl font-bold tabular-nums text-ink">
              {safeTasks}
              <span className="text-sm font-normal text-ink-muted"> / {tasks.length}</span>
            </div>
            <div className="mt-2 text-xs text-ink-muted">
              {report?.unacknowledged_alerts ?? 0} open alerts · {report?.open_incidents ?? 0} incidents
            </div>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-4">
        <div className="frost-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-ink">Latest Schedule Snapshot</h2>
            <Link to="/manager/optimization" className="inline-flex items-center gap-1 text-xs font-medium text-frost-500 hover:underline">
              Open <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {report?.latest_optimization?.schedule_id ? (
            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="frost-surface rounded-xl p-3">
                <div className="text-ink-muted">Status</div>
                <div className="mt-1 font-bold capitalize text-[#2B6B4D]">{report.latest_optimization.status}</div>
              </div>
              <div className="frost-surface rounded-xl p-3">
                <div className="text-ink-muted">Risk Lowered</div>
                <div className="mt-1 text-lg font-bold tabular-nums text-frost-600">-{report.latest_optimization.risk_reduction_pct}%</div>
              </div>
              <div className="frost-surface rounded-xl p-3">
                <div className="text-ink-muted">Crew Usage</div>
                <div className="mt-1 text-lg font-bold tabular-nums text-ink">{report.latest_optimization.utilization_pct}%</div>
              </div>
            </div>
          ) : (
            <p className="text-xs text-ink-muted">No schedule generated yet.</p>
          )}
        </div>

        <div className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink">Quick Actions</h2>
          <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
            {[
              { to: "/manager/risk", title: "Risk & Today's Crew", sub: "See who's scheduled and why" },
              { to: "/manager/optimization", title: "Smart Schedule", sub: "Plan safe shift windows" },
              { to: "/manager/protection", title: "Safety & PPE", sub: "Checklist & active holds" },
              { to: "/manager/incidents", title: "Incidents", sub: "Alerts & worker requests" },
            ].map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className="frost-surface rounded-xl p-3.5 hover:border-frost-400 hover:bg-pastel-ice transition"
              >
                <div className="font-semibold text-ink">{item.title}</div>
                <div className="text-ink-muted mt-0.5">{item.sub}</div>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
