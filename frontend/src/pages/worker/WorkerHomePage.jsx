import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert, ThermometerSnowflake, CheckCircle2, PhoneCall, Mic } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { DataSourceBadge, RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage, formatHour } from "../../utils/formatters";

export function WorkerHomePage() {
  const { user, sites } = useAuth();
  const [myRisk, setMyRisk] = useState(null);
  const [schedule, setSchedule] = useState(null);
  const [workerProfile, setWorkerProfile] = useState(null);
  const [weatherInfo, setWeatherInfo] = useState(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    if (!user?.worker_id) return;
    setError("");
    try {
      const [r, s, wp] = await Promise.all([
        api.getMyWorkerRisk(),
        api.getMySchedule(),
        api.listWorkers(),
      ]);
      setMyRisk(r);
      setSchedule(s);
      const meW = wp[0];
      setWorkerProfile(meW);
      if (meW?.site_id) {
        setWeatherInfo(await api.getWeather(meW.site_id));
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [user]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSupervisorSos = async () => {
    setError("");
    try {
      await api.requestSupervisorAssistance(workerProfile?.site_id || sites[0]?.id, "Worker requested immediate assistance from shift dashboard.");
      setMsg("Supervisor assistance alert sent immediately.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{msg}</div>}

      {/* Personal Risk + Weather Hero */}
      <div className="frost-card rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-400">Personal Winter Risk</div>
            <div className="text-3xl font-bold text-white mt-0.5">
              {myRisk?.score?.toFixed(0) ?? "--"}
              <span className="text-sm text-slate-400">/100</span>
            </div>
          </div>
          <RiskBadge band={myRisk?.risk_band || "low"} />
        </div>
        {weatherInfo?.weather && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-arctic-950 p-3 text-xs border border-slate-800">
            <div>
              <div className="text-slate-400">Local Weather</div>
              <div className="font-semibold text-white">
                {weatherInfo.weather.temperature_c}°C (Wind Chill {weatherInfo.weather.wind_chill_c}°C) • Vis {weatherInfo.weather.visibility_m}m
              </div>
            </div>
            <DataSourceBadge source={weatherInfo.data_source} />
          </div>
        )}
      </div>

      {/* Quick Mobile Actions */}
      <div className="grid grid-cols-2 gap-3 text-xs">
        <Link to="/worker/copilot" className="frost-card rounded-xl p-3.5 flex items-center gap-2.5 hover:border-sky-400">
          <Mic className="h-5 w-5 text-sky-400 shrink-0" />
          <div>
            <div className="font-bold text-white">Ask Voice Copilot</div>
            <div className="text-[11px] text-slate-400">EN / Hindi / Hinglish</div>
          </div>
        </Link>
        <button
          type="button"
          onClick={handleSupervisorSos}
          className="rounded-xl border border-rose-500/40 bg-rose-500/15 p-3.5 flex items-center gap-2.5 text-left hover:bg-rose-500/25"
        >
          <PhoneCall className="h-5 w-5 text-rose-400 shrink-0" />
          <div>
            <div className="font-bold text-white">Supervisor Assist</div>
            <div className="text-[11px] text-rose-200">Instant priority alert</div>
          </div>
        </button>
      </div>

      {/* Exposure & PPE */}
      {workerProfile && (
        <div className="frost-card rounded-2xl p-4 grid grid-cols-2 gap-3 text-xs">
          <div>
            <div className="text-slate-400 flex items-center gap-1"><ThermometerSnowflake className="h-3.5 w-3.5 text-sky-400" /> Cold Exposure</div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {workerProfile.current_exposure_min}/{workerProfile.max_continuous_exposure_min} min
            </div>
          </div>
          <div>
            <div className="text-slate-400 flex items-center gap-1"><ShieldAlert className="h-3.5 w-3.5 text-amber-400" /> PPE Status</div>
            <div className={`mt-1 text-base font-bold uppercase ${workerProfile.ppe_compliance_status === "verified" ? "text-emerald-300" : "text-rose-300"}`}>
              {workerProfile.ppe_compliance_status}
            </div>
          </div>
        </div>
      )}

      {/* Today's Tasks */}
      <div className="frost-card rounded-2xl p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-white">Today's Shift Assignments</h2>
          <Link to="/worker/tasks" className="text-xs text-sky-400 hover:underline">Full Schedule →</Link>
        </div>
        {!schedule?.assignments?.length ? (
          <p className="text-xs text-slate-400">No tasks assigned in active schedule yet.</p>
        ) : (
          schedule.assignments.map((a) => (
            <div key={a.id} className="rounded-xl border border-slate-800 bg-arctic-950 p-3 flex items-center justify-between gap-2 text-xs">
              <div>
                <div className="font-semibold text-white">{a.task_title}</div>
                <div className="text-[11px] text-slate-400 font-mono">
                  {formatHour(a.start_hour)} – {formatHour(a.end_hour)} • {a.assignment_type}
                </div>
              </div>
              {a.acknowledged_by_worker ? (
                <span className="inline-flex items-center gap-1 text-emerald-300 font-semibold"><CheckCircle2 className="h-4 w-4" /> Ack</span>
              ) : (
                <button
                  type="button"
                  onClick={() => api.acknowledgeAssignment(a.id).then(loadData)}
                  className="rounded-lg bg-sky-500 px-2.5 py-1 font-semibold text-slate-950"
                >
                  Acknowledge
                </button>
              )}
            </div>
          ))
        )}
      </div>

      {/* Safety Precautions */}
      {myRisk?.recommendations?.length > 0 && (
        <div className="frost-card rounded-2xl p-4 space-y-1.5 text-xs">
          <h2 className="text-sm font-bold text-white">Active Safety Precautions</h2>
          {myRisk.recommendations.map((rec, i) => (
            <p key={i} className="text-slate-300">• {rec}</p>
          ))}
        </div>
      )}
    </div>
  );
}
