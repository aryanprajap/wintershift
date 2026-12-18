import React, { useEffect, useState } from "react";
import { Settings } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function SettingsProfilePage() {
  const { user } = useAuth();
  const [org, setOrg] = useState(null);
  const [industry, setIndustry] = useState("construction");
  const [coldCutoff, setColdCutoff] = useState(-12);
  const [fogCutoff, setFogCutoff] = useState(200);
  const [windCutoff, setWindCutoff] = useState(42);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.getOrg().then((data) => {
      setOrg(data);
      setIndustry(data.industry_type);
      const t = data.risk_config_json?.thresholds || {};
      if (t.extreme_cold_wind_chill_c !== undefined) setColdCutoff(t.extreme_cold_wind_chill_c);
      if (t.dense_fog_visibility_m !== undefined) setFogCutoff(t.dense_fog_visibility_m);
      if (t.high_wind_kmh !== undefined) setWindCutoff(t.high_wind_kmh);
    }).catch((err) => setError(extractErrorMessage(err)));
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      const updated = await api.updateOrg({
        industry_type: industry,
        risk_config_json: {
          ...(org?.risk_config_json || {}),
          thresholds: {
            ...(org?.risk_config_json?.thresholds || {}),
            extreme_cold_wind_chill_c: Number(coldCutoff),
            dense_fog_visibility_m: Number(fogCutoff),
            high_wind_kmh: Number(windCutoff),
          },
        },
      });
      setOrg(updated);
      setMsg("Organization industry preset & configurable safety thresholds saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5 max-w-2xl">
      <h1 className="text-xl font-bold text-white flex items-center gap-2">
        <Settings className="h-5 w-5 text-sky-400" /> Organization Settings &amp; User Profile
      </h1>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/15 p-3 text-xs text-emerald-200">{msg}</div>}

      <div className="frost-card rounded-2xl p-5 space-y-2 text-xs">
        <h2 className="text-sm font-bold text-white">Authenticated Profile</h2>
        <p className="text-slate-300">Name: <strong>{user?.full_name}</strong></p>
        <p className="text-slate-300">Email: <span className="font-mono">{user?.email}</span></p>
        <p className="text-slate-300">Role: <span className="uppercase font-semibold text-sky-300">{user?.role}</span></p>
      </div>

      <form onSubmit={handleSave} className="frost-card rounded-2xl p-5 space-y-4 text-xs">
        <h2 className="text-sm font-bold text-white">Configurable Prototype Industry Risk Rules</h2>
        <div>
          <label className="block text-slate-300 mb-1">Industry Preset</label>
          <select value={industry} onChange={(e) => setIndustry(e.target.value)} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white">
            <option value="construction">Construction &amp; Infrastructure</option>
            <option value="logistics">Logistics &amp; Transportation</option>
            <option value="municipal">Municipal &amp; Public Services</option>
          </select>
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-slate-300 mb-1">Extreme Wind Chill (°C)</label>
            <input type="number" step="0.5" value={coldCutoff} onChange={(e) => setColdCutoff(e.target.value)} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
          </div>
          <div>
            <label className="block text-slate-300 mb-1">Dense Fog Cutoff (m)</label>
            <input type="number" value={fogCutoff} onChange={(e) => setFogCutoff(e.target.value)} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
          </div>
          <div>
            <label className="block text-slate-300 mb-1">High Wind Limit (km/h)</label>
            <input type="number" value={windCutoff} onChange={(e) => setWindCutoff(e.target.value)} className="w-full rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
          </div>
        </div>
        <button type="submit" className="rounded-xl bg-sky-500 px-4 py-2 font-semibold text-slate-950 hover:bg-sky-400">
          Save Thresholds
        </button>
      </form>
    </div>
  );
}
