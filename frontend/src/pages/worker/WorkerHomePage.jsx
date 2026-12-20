import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, ThermometerSnowflake, CheckCircle2, PhoneCall, Mic, UserCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { RiskBadge } from "../../components/StatusBadges";
import { extractErrorMessage, formatTimeWindow } from "../../utils/formatters";

export function WorkerHomePage() {
  const { user, sites } = useAuth();
  const [myRisk, setMyRisk] = useState(null);
  const [schedule, setSchedule] = useState(null);
  const [workerProfile, setWorkerProfile] = useState(null);
  const [weatherInfo, setWeatherInfo] = useState(null);
  const [helpNote, setHelpNote] = useState("");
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

  const handleRequestHelp = async () => {
    setError("");
    try {
      await api.requestSupervisorAssistance(
        workerProfile?.site_id || sites[0]?.id,
        helpNote.trim() || "Need help on site right now."
      );
      setHelpNote("");
      setMsg("Help request sent! Your manager will reply in Important Messages.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const managerName = schedule?.manager_name || user?.manager_name || "Site Manager";
  const supervisorName = schedule?.supervisor_name || user?.supervisor_name;

  return (
    <div className="space-y-4">
      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {msg && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{msg}</div>}

      {/* Manager & Site Card */}
      <div className="frost-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-pastel-ice text-frost-500 flex items-center justify-center shrink-0">
            <UserCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-[11px] text-ink-muted">Your Manager</div>
            <div className="text-sm font-bold text-ink">{managerName}</div>
            {supervisorName && (
              <div className="text-[11px] text-ink-muted">Supervisor: {supervisorName}</div>
            )}
          </div>
        </div>
        <RiskBadge band={myRisk?.risk_band || "low"} score={myRisk?.score} />
      </div>

      {/* Weather + Safety Snapshot */}
      {weatherInfo?.weather && (
        <div className="frost-card rounded-2xl p-4 grid grid-cols-3 gap-3 text-center">
          <div className="frost-surface rounded-xl p-2.5">
            <div className="text-[11px] text-ink-muted">Temp</div>
            <div className="text-lg font-bold tabular-nums text-ink">{weatherInfo.weather.temperature_c}°C</div>
          </div>
          <div className="frost-surface rounded-xl p-2.5">
            <div className="text-[11px] text-ink-muted">Feels Like</div>
            <div className="text-lg font-bold tabular-nums text-frost-600">{weatherInfo.weather.wind_chill_c}°C</div>
          </div>
          <div className="frost-surface rounded-xl p-2.5">
            <div className="text-[11px] text-ink-muted">Visibility</div>
            <div className="text-lg font-bold tabular-nums text-ink">{weatherInfo.weather.visibility_m}m</div>
          </div>
        </div>
      )}

      {/* Quick Actions */}
      <div className="grid sm:grid-cols-2 gap-3 text-xs">
        <Link
          to="/worker/copilot"
          className="frost-card rounded-2xl p-4 flex items-center gap-3 hover:border-frost-400 hover:bg-pastel-ice/50 transition"
        >
          <div className="h-10 w-10 rounded-xl bg-pastel-lavender text-[#53468F] flex items-center justify-center shrink-0">
            <Mic className="h-5 w-5" />
          </div>
          <div>
            <div className="font-bold text-ink">Safety Assistant</div>
            <div className="text-[11px] text-ink-muted">English · Hindi · Hinglish</div>
          </div>
        </Link>

        <div className="rounded-2xl border border-[#F2C0CA] bg-[#FCE8EC]/70 p-4 space-y-2">
          <div className="flex items-center gap-2 font-bold text-[#963042]">
            <PhoneCall className="h-4 w-4" /> Need Help?
          </div>
          <div className="flex gap-2">
            <input
              value={helpNote}
              onChange={(e) => setHelpNote(e.target.value)}
              placeholder="Quick note (optional)..."
              className="frost-input flex-1 px-2.5 py-1.5 text-xs bg-white"
            />
            <button
              type="button"
              onClick={handleRequestHelp}
              className="rounded-xl bg-[#C24B5F] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#AA3E51]"
            >
              Call Help
            </button>
          </div>
        </div>
      </div>

      {/* Cold Time & Gear */}
      {workerProfile && (
        <div className="frost-card rounded-2xl p-4 grid grid-cols-2 gap-3 text-xs">
          <div className="frost-surface rounded-xl p-3">
            <div className="text-ink-muted flex items-center gap-1">
              <ThermometerSnowflake className="h-3.5 w-3.5 text-frost-500" /> Cold Time
            </div>
            <div className="mt-1 text-base font-bold tabular-nums text-ink">
              {workerProfile.current_exposure_min} / {workerProfile.max_continuous_exposure_min} min
            </div>
          </div>
          <div className="frost-surface rounded-xl p-3">
            <div className="text-ink-muted flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5 text-[#3D8B68]" /> Safety Gear
            </div>
            <div className={`mt-1 text-base font-bold ${workerProfile.ppe_compliance_status === "verified" ? "text-[#2B6B4D]" : "text-[#963042]"}`}>
              {workerProfile.ppe_compliance_status === "verified" ? "All Ready" : "Check Gear"}
            </div>
          </div>
        </div>
      )}

      {/* Today's Tasks */}
      <div className="frost-card rounded-2xl p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink">Today's Plan</h2>
          <Link to="/worker/tasks" className="text-xs font-medium text-frost-500 hover:underline">
            See all →
          </Link>
        </div>
        {!schedule?.assignments?.length ? (
          <p className="text-xs text-ink-muted">No tasks assigned yet.</p>
        ) : (
          schedule.assignments.map((a) => (
            <div key={a.id} className="frost-surface rounded-xl p-3 flex items-center justify-between gap-2 text-xs">
              <div>
                <div className="font-semibold text-ink">{a.task_title}</div>
                <div className="text-[11px] text-ink-muted tabular-nums">
                  {formatTimeWindow(a.start_hour, a.end_hour)}
                </div>
              </div>
              {a.acknowledged_by_worker ? (
                <span className="inline-flex items-center gap-1 text-[#2B6B4D] font-semibold">
                  <CheckCircle2 className="h-4 w-4" /> Confirmed
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => api.acknowledgeAssignment(a.id).then(loadData)}
                  className="rounded-xl bg-frost-500 px-3 py-1.5 font-semibold text-white hover:bg-frost-600"
                >
                  Confirm
                </button>
              )}
            </div>
          ))
        )}
      </div>

      {/* Friendly Safety Tips */}
      {myRisk?.recommendations?.length > 0 && (
        <div className="frost-card rounded-2xl p-4 space-y-1.5 text-xs">
          <h2 className="text-sm font-bold text-ink">Stay Safe Today</h2>
          {myRisk.recommendations.map((rec, i) => (
            <p key={i} className="text-ink-secondary">• {rec}</p>
          ))}
        </div>
      )}
    </div>
  );
}
