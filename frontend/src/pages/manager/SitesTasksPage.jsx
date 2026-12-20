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
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-ink flex items-center gap-2">
          <MapPinned className="h-5 w-5 text-frost-500" /> Sites &amp; Tasks
        </h1>
        <p className="text-xs text-ink-muted">Manage work locations and daily tasks.</p>
      </div>
      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}

      <div className="grid lg:grid-cols-2 gap-5">
        <form onSubmit={handleCreateSite} className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-frost-500" /> Add Site
          </h2>
          <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
            <input required placeholder="Site Name" value={siteForm.name} onChange={(e) => setSiteForm({ ...siteForm, name: e.target.value })} className="frost-input px-3 py-2" />
            <input required placeholder="Code (e.g. KULLU-03)" value={siteForm.code} onChange={(e) => setSiteForm({ ...siteForm, code: e.target.value })} className="frost-input px-3 py-2" />
            <input required placeholder="City" value={siteForm.city} onChange={(e) => setSiteForm({ ...siteForm, city: e.target.value })} className="frost-input px-3 py-2" />
            <select value={siteForm.industry_type} onChange={(e) => setSiteForm({ ...siteForm, industry_type: e.target.value })} className="frost-input px-3 py-2">
              <option value="construction">Construction</option>
              <option value="logistics">Logistics</option>
              <option value="municipal">Municipal</option>
            </select>
            <input type="number" step="0.0001" placeholder="Lat" value={siteForm.latitude} onChange={(e) => setSiteForm({ ...siteForm, latitude: e.target.value })} className="frost-input px-3 py-2" />
            <input type="number" step="0.0001" placeholder="Lon" value={siteForm.longitude} onChange={(e) => setSiteForm({ ...siteForm, longitude: e.target.value })} className="frost-input px-3 py-2" />
          </div>
          <button type="submit" className="rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600">
            Create Site
          </button>
          <div className="pt-2 space-y-1.5 text-xs">
            {sites.map((s) => (
              <div key={s.id} className="frost-surface flex justify-between rounded-xl px-3 py-2">
                <span className="font-medium text-ink">{s.name} ({s.code})</span>
                <span className="text-ink-muted capitalize">{s.city} · {s.industry_type}</span>
              </div>
            ))}
          </div>
        </form>

        <form onSubmit={handleCreateTask} className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink flex items-center gap-2">
            <PlusCircle className="h-4 w-4 text-[#3D8B68]" /> Add Task
          </h2>
          <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
            <input required placeholder="Task Title" value={taskForm.title} onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })} className="sm:col-span-2 frost-input px-3 py-2" />
            <input placeholder="Required Skill" value={taskForm.required_skill} onChange={(e) => setTaskForm({ ...taskForm, required_skill: e.target.value })} className="frost-input px-3 py-2" />
            <select value={taskForm.outdoor_exposure_level} onChange={(e) => setTaskForm({ ...taskForm, outdoor_exposure_level: e.target.value })} className="frost-input px-3 py-2">
              <option value="indoor">Indoor</option>
              <option value="sheltered">Sheltered</option>
              <option value="moderate">Moderate Outdoor</option>
              <option value="high">High Outdoor</option>
              <option value="extreme">Extreme Outdoor</option>
            </select>
            <input type="number" min="1" max="5" placeholder="Priority 1–5" value={taskForm.priority} onChange={(e) => setTaskForm({ ...taskForm, priority: e.target.value })} className="frost-input px-3 py-2" />
            <label className="flex items-center gap-2 rounded-xl border border-mist-200 bg-mist-50 px-3 py-2 text-ink-secondary">
              <input type="checkbox" checked={taskForm.machinery_involved} onChange={(e) => setTaskForm({ ...taskForm, machinery_involved: e.target.checked })} className="accent-frost-500" />
              Machinery used
            </label>
          </div>
          <button type="submit" className="rounded-xl bg-[#3D8B68] px-4 py-2 text-xs font-semibold text-white hover:bg-[#317254]">
            Create Task
          </button>
        </form>
      </div>

      <div className="frost-card rounded-2xl p-5 overflow-x-auto">
        <h2 className="mb-3 text-sm font-bold text-ink">Site Tasks</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-mist-200 text-ink-muted">
            <tr>
              <th className="py-2 pr-3 font-medium">Task</th>
              <th className="py-2 pr-3 font-medium">Skill</th>
              <th className="py-2 pr-3 font-medium">Setting</th>
              <th className="py-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mist-100">
            {tasks.map((t) => (
              <tr key={t.id}>
                <td className="py-2.5 pr-3 font-semibold text-ink">{t.title}</td>
                <td className="py-2.5 pr-3 text-frost-600">{(t.requirements?.required_skill || "").replace(/_/g, " ")}</td>
                <td className="py-2.5 pr-3 capitalize text-ink-secondary">{t.outdoor_exposure_level}{t.machinery_involved ? " · Machinery" : ""}</td>
                <td className="py-2.5">
                  <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold capitalize ${t.is_safety_restricted ? "bg-[#FCE8EC] text-[#963042]" : "bg-pastel-ice text-frost-600"}`}>
                    {t.is_safety_restricted ? "Paused" : t.status}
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
