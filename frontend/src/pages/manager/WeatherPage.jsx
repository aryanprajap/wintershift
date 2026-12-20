import React, { useCallback, useEffect, useState } from "react";
import { CloudSnow, RefreshCw, RotateCcw } from "lucide-react";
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
        `Simulated ${scenario.replace("_", " ")} active. Safety Hold: ${res.protection_evaluation?.protection_mode_active ? "On" : "Off"}.`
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
      await api.resetWeatherLive(selectedSiteId);
      setStatusMsg("Switched back to live weather.");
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
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <CloudSnow className="h-5 w-5 text-frost-500" /> Weather
          </h1>
          <p className="text-xs text-ink-muted">Live site conditions, forecast, and scenario testing.</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => loadWeather(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-frost-600"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh Live
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleResetLive}
            className="inline-flex items-center gap-1.5 rounded-xl border border-mist-200 bg-white px-3.5 py-2 text-xs font-medium text-ink-secondary hover:bg-mist-100"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Live
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {statusMsg && <div className="rounded-xl border border-[#C8DAEE] bg-pastel-ice p-3 text-xs text-frost-600">{statusMsg}</div>}

      {loading ? (
        <div className="frost-card h-40 rounded-2xl animate-pulse" />
      ) : (
        current?.weather && (
          <div className="frost-card rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs text-ink-muted">{formatTimestamp(current.weather.recorded_at)}</div>
                <div className="text-lg font-bold text-ink">{current.weather.condition_summary}</div>
              </div>
              <DataSourceBadge source={current.data_source} />
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
              {[
                { label: "Temp", val: `${current.weather.temperature_c}°C`, accent: "text-ink" },
                { label: "Feels Like", val: `${current.weather.wind_chill_c}°C`, accent: "text-frost-600" },
                { label: "Wind", val: `${current.weather.wind_speed_kmh} km/h`, accent: "text-ink" },
                { label: "Visibility", val: `${current.weather.visibility_m} m`, accent: "text-ink" },
                { label: "Humidity", val: `${current.weather.humidity_pct}%`, accent: "text-ink" },
                { label: "Ice Risk", val: current.weather.ice_risk_index, accent: "text-[#9A4D21]" },
              ].map((m) => (
                <div key={m.label} className="frost-surface rounded-xl p-3">
                  <div className="text-ink-muted">{m.label}</div>
                  <div className={`mt-1 text-lg font-bold tabular-nums ${m.accent}`}>{m.val}</div>
                </div>
              ))}
            </div>
          </div>
        )
      )}

      <div className="frost-card rounded-2xl p-5">
        <div className="text-sm font-bold text-ink">Test Weather Scenarios</div>
        <div className="mt-3 flex flex-wrap gap-2">
          {[
            { id: "extreme_cold", label: "Extreme Cold (-16.5°C)" },
            { id: "dense_fog", label: "Dense Fog (110 m)" },
            { id: "high_wind", label: "High Wind (54 km/h)" },
            { id: "blizzard", label: "Blizzard" },
          ].map((sc) => (
            <button
              key={sc.id}
              type="button"
              disabled={busy}
              onClick={() => handleSimulate(sc.id)}
              className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] px-3.5 py-2 text-xs font-semibold text-[#963042] hover:bg-[#F9D8DF] disabled:opacity-50"
            >
              {sc.label}
            </button>
          ))}
        </div>
      </div>

      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-ink">24-Hour Forecast</h2>
        {chartData.length === 0 ? (
          <p className="text-xs text-ink-muted">No forecast data yet.</p>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5ECF5" />
                <XAxis dataKey="horizon" stroke="#7B889B" fontSize={12} />
                <YAxis stroke="#7B889B" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E3E9F2", borderRadius: 12, color: "#1E293B" }} />
                <Line type="monotone" dataKey="temp" name="Temp (°C)" stroke="#4A6FA5" strokeWidth={2.2} dot={false} />
                <Line type="monotone" dataKey="windChill" name="Feels Like (°C)" stroke="#CC6E38" strokeWidth={2.2} dot={false} />
                <Line type="monotone" dataKey="wind" name="Wind (km/h)" stroke="#7E6BC4" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="frost-card rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold text-ink">Recent Readings</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-mist-200 text-ink-muted">
              <tr>
                <th className="py-2 pr-3 font-medium">Time</th>
                <th className="py-2 pr-3 font-medium">Source</th>
                <th className="py-2 pr-3 font-medium">Temp / Feels Like</th>
                <th className="py-2 pr-3 font-medium">Wind</th>
                <th className="py-2 pr-3 font-medium">Visibility</th>
                <th className="py-2 font-medium">Condition</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mist-100">
              {history.slice(0, 10).map((row) => (
                <tr key={row.id}>
                  <td className="py-2.5 pr-3 text-ink-secondary">{formatTimestamp(row.recorded_at)}</td>
                  <td className="py-2.5 pr-3"><DataSourceBadge source={row.data_source} /></td>
                  <td className="py-2.5 pr-3 tabular-nums font-medium">{row.temperature_c}°C / {row.wind_chill_c}°C</td>
                  <td className="py-2.5 pr-3 tabular-nums">{row.wind_speed_kmh} km/h</td>
                  <td className="py-2.5 pr-3 tabular-nums">{row.visibility_m} m</td>
                  <td className="py-2.5 text-ink-secondary">{row.condition_summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
