import React, { useCallback, useEffect, useState } from "react";
import { CloudSnow, RefreshCw, AlertTriangle, RotateCcw } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { DataSourceBadge } from "../../components/StatusBadges";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function WeatherPage() {
  const { selectedSiteId, reloadSites } = useAuth();
  const [current, setCurrent] = useState(null);
  const [forecast, setForecast] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  const loadWeather = useCallback(async (force = false) => {
    if (!selectedSiteId) return;
    setLoading(true);
    setError("");
    try {
      const [w, fc, hist] = await Promise.all([
        api.getWeather(selectedSiteId, force),
        api.getForecast(selectedSiteId),
        api.getWeatherHistory(selectedSiteId),
      ]);
      setCurrent(w);
      setForecast(fc);
      setHistory(hist);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadWeather(false);
  }, [loadWeather]);

  const handleSimulate = async (scenario) => {
    setBusy(true);
    setError("");
    setStatusMsg("");
    try {
      const res = await api.simulateWeather(selectedSiteId, { scenario });
      setStatusMsg(
        `Injected SIMULATED scenario '${scenario}'. Protection Mode active: ${res.protection_evaluation?.protection_mode_active ? "YES" : "NO"}.`
      );
      await reloadSites();
      await loadWeather(false);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleResetLive = async () => {
    setBusy(true);
    setError("");
    setStatusMsg("");
    try {
      const res = await api.resetWeatherLive(selectedSiteId);
      setStatusMsg(`Weather reset to ${res.data_source.toUpperCase()} source.`);
      await reloadSites();
      await loadWeather(false);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const chartData = forecast.map((f) => ({
    horizon: `+${f.forecast_horizon_hr}h`,
    temp: f.temperature_c,
    windChill: f.wind_chill_c,
    wind: f.wind_speed_kmh,
  }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <CloudSnow className="h-5 w-5 text-sky-400" />
            Weather Intelligence &amp; Deterioration Controls
          </h1>
          <p className="text-xs text-slate-400">
            Open-Meteo live telemetry with freshness validation, historical logs, and explicit simulation controls.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => loadWeather(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Sync Live Weather
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleResetLive}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-arctic-900 px-3.5 py-2 text-xs text-slate-200 hover:border-sky-400"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Live
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {statusMsg && <div className="rounded-xl border border-sky-500/40 bg-sky-500/15 p-3 text-xs text-sky-200">{statusMsg}</div>}

      {loading ? (
        <div className="frost-card h-44 rounded-2xl animate-pulse" />
      ) : (
        current?.weather && (
          <div className="frost-card rounded-2xl p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <div className="text-xs text-slate-400">Current Observation • {formatTimestamp(current.weather.recorded_at)}</div>
                <div className="text-lg font-bold text-white">{current.weather.condition_summary}</div>
              </div>
              <div className="flex items-center gap-2">
                <DataSourceBadge source={current.data_source} />
                <span className="rounded border border-slate-700 px-2 py-0.5 text-[11px] text-slate-300">
                  {current.is_fresh ? "FRESH" : "STALE"}
                </span>
              </div>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Temperature</div>
                <div className="mt-1 text-lg font-bold text-white">{current.weather.temperature_c}°C</div>
              </div>
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Wind Chill</div>
                <div className="mt-1 text-lg font-bold text-sky-300">{current.weather.wind_chill_c}°C</div>
              </div>
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Wind Speed</div>
                <div className="mt-1 text-lg font-bold text-white">{current.weather.wind_speed_kmh} km/h</div>
              </div>
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Visibility</div>
                <div className="mt-1 text-lg font-bold text-white">{current.weather.visibility_m} m</div>
              </div>
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Humidity</div>
                <div className="mt-1 text-lg font-bold text-white">{current.weather.humidity_pct}%</div>
              </div>
              <div className="rounded-xl bg-arctic-950 p-3 border border-slate-800">
                <div className="text-slate-400">Ice Risk Index</div>
                <div className="mt-1 text-lg font-bold text-amber-300">{current.weather.ice_risk_index}</div>
              </div>
            </div>
          </div>
        )
      )}

      {/* Simulation Controls */}
      <div className="frost-card rounded-2xl p-5">
        <h2 className="text-sm font-bold text-white flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-rose-400" />
          Demo / Stress-Test Weather Deterioration (Explicitly Labelled SIMULATED)
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Inject severe weather to verify real-time Risk Reassessment and automatic Protection Mode activation.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {[
            { id: "extreme_cold", label: "Simulate Extreme Cold (-16.5°C)" },
            { id: "dense_fog", label: "Simulate Dense Fog (110 m)" },
            { id: "high_wind", label: "Simulate High Gale (54 km/h)" },
            { id: "blizzard", label: "Simulate Severe Blizzard" },
          ].map((sc) => (
            <button
              key={sc.id}
              type="button"
              disabled={busy}
              onClick={() => handleSimulate(sc.id)}
              className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-semibold text-rose-200 hover:bg-rose-500/20 disabled:opacity-50"
            >
              {sc.label}
            </button>
          ))}
        </div>
      </div>

      {/* Forecast Chart */}
      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-white">24-Hour Temperature, Wind Chill &amp; Wind Forecast</h2>
        {chartData.length === 0 ? (
          <p className="text-xs text-slate-400">No forecast data available.</p>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="horizon" stroke="#94A3B8" fontSize={12} />
                <YAxis stroke="#94A3B8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#334155", color: "#fff" }} />
                <Line type="monotone" dataKey="temp" name="Temp (°C)" stroke="#38BDF8" strokeWidth={2} />
                <Line type="monotone" dataKey="windChill" name="Wind Chill (°C)" stroke="#F97316" strokeWidth={2} />
                <Line type="monotone" dataKey="wind" name="Wind (km/h)" stroke="#A78BFA" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Weather History */}
      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-white">Recorded Weather History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Temp / Chill</th>
                <th className="py-2 pr-3">Wind</th>
                <th className="py-2 pr-3">Visibility</th>
                <th className="py-2">Condition</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {history.slice(0, 10).map((row) => (
                <tr key={row.id}>
                  <td className="py-2 pr-3 text-slate-300">{formatTimestamp(row.recorded_at)}</td>
                  <td className="py-2 pr-3"><DataSourceBadge source={row.data_source} /></td>
                  <td className="py-2 pr-3 font-mono">{row.temperature_c}°C / {row.wind_chill_c}°C</td>
                  <td className="py-2 pr-3 font-mono">{row.wind_speed_kmh} km/h</td>
                  <td className="py-2 pr-3 font-mono">{row.visibility_m} m</td>
                  <td className="py-2 text-slate-300">{row.condition_summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
