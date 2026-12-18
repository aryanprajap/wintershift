import React, { useCallback, useEffect, useState } from "react";
import { MapPinned, PlusCircle } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function SitesTasksPage() {
  const { sites, selectedSiteId, reloadSites } = useAuth();
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState("");
  const [siteForm, setSiteForm] = useState({ name: "", code: "", city: "", latitude: 32.24, longitude: 77.18, industry_type: "construction", elevation_m: 1800 });
  const [taskForm, setTaskForm] = useState({
    title: "",
    description: "",
    priority: 4,
    estimated_duration_min: 120,
    outdoor_exposure_level: "high",
    machinery_involved: false,
    required_skill: "general_winter_ops",
    min_visibility_m: 200,
    max_wind_kmh: 40,
  });

  const loadTasks = useCallback(async () => {
    if (!selectedSiteId) return;
    try {
      setTasks(await api.listTasks(selectedSiteId));
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const handleCreateSite = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createSite({ ...siteForm, latitude: Number(siteForm.latitude), longitude: Number(siteForm.longitude), elevation_m: Number(siteForm.elevation_m) });
      setSiteForm({ ...siteForm, name: "", code: "", city: "" });
      await reloadSites();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleCreateTask = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createTask({
        site_id: selectedSiteId,
        title: taskForm.title,
        description: taskForm.description,
        priority: Number(taskForm.priority),
        estimated_duration_min: Number(taskForm.estimated_duration_min),
        outdoor_exposure_level: taskForm.outdoor_exposure_level,
        machinery_involved: taskForm.machinery_involved,
        requirements: {
          required_skill: taskForm.required_skill,
          min_visibility_m: Number(taskForm.min_visibility_m),
          max_wind_kmh: Number(taskForm.max_wind_kmh),
          min_temp_c: -14,
          required_ppe_json: ["insulated_thermal_jacket", "cold_weather_gloves"],
          required_equipment: "standard_kit",
          equipment_available: true,
        },
      });
      setTaskForm({ ...taskForm, title: "", description: "" });
      loadTasks();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-white flex items-center gap-2">
        <MapPinned className="h-5 w-5 text-sky-400" /> Sites &amp; Tasks Management
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}

      <div className="grid lg:grid-cols-2 gap-5">
        <form onSubmit={handleCreateSite} className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-sky-400" /> Add Work Site
          </h2>
          <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
            <input required placeholder="Site Name" value={siteForm.name} onChange={(e) => setSiteForm({ ...siteForm, name: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <input required placeholder="Code (e.g. KULLU-03)" value={siteForm.code} onChange={(e) => setSiteForm({ ...siteForm, code: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <input required placeholder="City" value={siteForm.city} onChange={(e) => setSiteForm({ ...siteForm, city: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <select value={siteForm.industry_type} onChange={(e) => setSiteForm({ ...siteForm, industry_type: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white">
              <option value="construction">Construction</option>
              <option value="logistics">Logistics</option>
              <option value="municipal">Municipal</option>
            </select>
            <input type="number" step="0.0001" placeholder="Lat" value={siteForm.latitude} onChange={(e) => setSiteForm({ ...siteForm, latitude: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <input type="number" step="0.0001" placeholder="Lon" value={siteForm.longitude} onChange={(e) => setSiteForm({ ...siteForm, longitude: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
          </div>
          <button type="submit" className="rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400">
            Create Site
          </button>
          <div className="pt-2 space-y-1 text-xs text-slate-400">
            {sites.map((s) => (
              <div key={s.id} className="flex justify-between rounded bg-arctic-950 px-2.5 py-1.5">
                <span className="text-slate-200">{s.name} ({s.code})</span>
                <span>{s.city} • {s.industry_type}</span>
              </div>
            ))}
          </div>
        </form>

        <form onSubmit={handleCreateTask} className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-emerald-400" /> Add Task to Selected Site
          </h2>
          <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
            <input required placeholder="Task Title" value={taskForm.title} onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })} className="sm:col-span-2 rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <input placeholder="Required Skill" value={taskForm.required_skill} onChange={(e) => setTaskForm({ ...taskForm, required_skill: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <select value={taskForm.outdoor_exposure_level} onChange={(e) => setTaskForm({ ...taskForm, outdoor_exposure_level: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white">
              <option value="indoor">Exposure: Indoor</option>
              <option value="sheltered">Exposure: Sheltered</option>
              <option value="moderate">Exposure: Moderate</option>
              <option value="high">Exposure: High</option>
              <option value="extreme">Exposure: Extreme</option>
            </select>
            <input type="number" min="1" max="5" placeholder="Priority 1-5" value={taskForm.priority} onChange={(e) => setTaskForm({ ...taskForm, priority: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-white" />
            <label className="flex items-center gap-2 rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-slate-200">
              <input type="checkbox" checked={taskForm.machinery_involved} onChange={(e) => setTaskForm({ ...taskForm, machinery_involved: e.target.checked })} />
              Machinery Involved
            </label>
          </div>
          <button type="submit" className="rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400">
            Create Task
          </button>
        </form>
      </div>

      <div className="frost-card rounded-2xl p-5 overflow-x-auto">
        <h2 className="mb-3 text-sm font-bold text-white">Site Tasks &amp; Safety Cutoffs</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2 pr-3">Task</th>
              <th className="py-2 pr-3">Skill</th>
              <th className="py-2 pr-3">Exposure</th>
              <th className="py-2 pr-3">Cutoffs</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {tasks.map((t) => (
              <tr key={t.id}>
                <td className="py-2 pr-3 font-semibold text-white">{t.title}</td>
                <td className="py-2 pr-3 font-mono text-sky-300">{t.requirements?.required_skill}</td>
                <td className="py-2 pr-3">{t.outdoor_exposure_level} {t.machinery_involved ? "• Machinery" : ""}</td>
                <td className="py-2 pr-3 font-mono text-slate-300">
                  Vis ≥ {t.requirements?.min_visibility_m}m • Wind ≤ {t.requirements?.max_wind_kmh} km/h
                </td>
                <td className="py-2">
                  <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${t.is_safety_restricted ? "bg-red-500/20 text-red-300" : "bg-sky-500/15 text-sky-300"}`}>
                    {t.is_safety_restricted ? "RESTRICTED" : t.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
