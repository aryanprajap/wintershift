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
      setMsg("Settings saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5 max-w-2xl">
      <div>
        <h1 className="text-xl font-bold text-ink flex items-center gap-2">
          <Settings className="h-5 w-5 text-frost-500" /> Settings
        </h1>
        <p className="text-xs text-ink-muted">Your account and safety limits.</p>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {msg && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{msg}</div>}

      <div className="frost-card rounded-2xl p-5 space-y-2 text-xs">
        <h2 className="text-sm font-bold text-ink">Profile</h2>
        <div className="text-ink-secondary">Name: <strong className="text-ink">{user?.full_name}</strong></div>
        <div className="text-ink-secondary">Email: <span className="font-medium text-ink">{user?.email}</span></div>
        <div className="text-ink-secondary">Role: <span className="capitalize font-semibold text-frost-600">{user?.role}</span></div>
      </div>

      <form onSubmit={handleSave} className="frost-card rounded-2xl p-5 space-y-4 text-xs">
        <h2 className="text-sm font-bold text-ink">Organization Safety Limits</h2>
        <div>
          <label className="block text-ink-secondary mb-1">Industry</label>
          <select value={industry} onChange={(e) => setIndustry(e.target.value)} className="frost-input w-full px-3 py-2 text-sm">
            <option value="construction">Construction &amp; Infrastructure</option>
            <option value="logistics">Logistics &amp; Transportation</option>
            <option value="municipal">Municipal &amp; Public Services</option>
          </select>
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-ink-secondary mb-1">Cold Limit (°C)</label>
            <input type="number" step="0.5" value={coldCutoff} onChange={(e) => setColdCutoff(e.target.value)} className="frost-input w-full px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-ink-secondary mb-1">Fog Limit (m)</label>
            <input type="number" value={fogCutoff} onChange={(e) => setFogCutoff(e.target.value)} className="frost-input w-full px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-ink-secondary mb-1">Wind Limit (km/h)</label>
            <input type="number" value={windCutoff} onChange={(e) => setWindCutoff(e.target.value)} className="frost-input w-full px-3 py-2 text-sm" />
          </div>
        </div>
        <button type="submit" className="rounded-xl bg-frost-500 px-4 py-2 font-semibold text-white hover:bg-frost-600">
          Save Settings
        </button>
      </form>
    </div>
  );
}
