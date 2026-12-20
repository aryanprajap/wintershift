import React, { useCallback, useEffect, useState } from "react";
import { UserPlus, Users, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage } from "../../utils/formatters";

export function WorkforcePage() {
  const { selectedSiteId } = useAuth();
  const [workers, setWorkers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedWorker, setSelectedWorker] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    employee_code: "",
    full_name: "",
    email: "",
    role_title: "Field Technician",
    cold_tolerance_level: "standard",
    max_continuous_exposure_min: 60,
    skill_name: "general_winter_ops",
  });

  const loadWorkers = useCallback(async () => {
    if (!selectedSiteId) return;
    setLoading(true);
    setError("");
    try {
      setWorkers(await api.listWorkers(selectedSiteId));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadWorkers();
  }, [loadWorkers]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createWorker({
        site_id: selectedSiteId,
        employee_code: form.employee_code,
        full_name: form.full_name,
        email: form.email || null,
        role_title: form.role_title,
        cold_tolerance_level: form.cold_tolerance_level,
        max_continuous_exposure_min: Number(form.max_continuous_exposure_min),
        skills: [{ skill_name: form.skill_name, certification_code: `CERT-${form.employee_code}`, verified: true }],
      });
      setShowCreate(false);
      setForm({ ...form, employee_code: "", full_name: "", email: "" });
      loadWorkers();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const toggleAvailability = async (w) => {
    try {
      await api.updateWorker(w.id, { is_available_today: !w.is_available_today });
      loadWorkers();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <Users className="h-5 w-5 text-frost-500" /> Workforce
          </h1>
          <p className="text-xs text-ink-muted">Manage crew availability, gear status, and skills.</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600"
        >
          {showCreate ? <X className="h-4 w-4" /> : <UserPlus className="h-4 w-4" />}
          {showCreate ? "Cancel" : "Add Worker"}
        </button>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}

      {showCreate && (
        <form onSubmit={handleCreate} className="frost-card rounded-2xl p-5 grid sm:grid-cols-3 gap-3 text-xs">
          <input required placeholder="Employee ID (e.g. FQ-109)" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} className="frost-input px-3 py-2" />
          <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="frost-input px-3 py-2" />
          <input type="email" placeholder="Email (optional)" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="frost-input px-3 py-2" />
          <input placeholder="Role" value={form.role_title} onChange={(e) => setForm({ ...form, role_title: e.target.value })} className="frost-input px-3 py-2" />
          <input placeholder="Skill (e.g. crane_rigging)" value={form.skill_name} onChange={(e) => setForm({ ...form, skill_name: e.target.value })} className="frost-input px-3 py-2" />
          <select value={form.cold_tolerance_level} onChange={(e) => setForm({ ...form, cold_tolerance_level: e.target.value })} className="frost-input px-3 py-2">
            <option value="low">Tolerance: Low</option>
            <option value="standard">Tolerance: Standard</option>
            <option value="high">Tolerance: High</option>
          </select>
          <button type="submit" className="sm:col-span-3 rounded-xl bg-[#3D8B68] py-2 font-semibold text-white hover:bg-[#317254]">
            Save Worker
          </button>
        </form>
      )}

      <div className="frost-card rounded-2xl p-5 overflow-x-auto">
        {loading ? (
          <p className="text-xs text-ink-muted">Loading crew...</p>
        ) : workers.length === 0 ? (
          <p className="text-xs text-ink-muted">No workers added yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-mist-200 text-ink-muted">
              <tr>
                <th className="py-2 pr-3 font-medium">Worker</th>
                <th className="py-2 pr-3 font-medium">Skills</th>
                <th className="py-2 pr-3 font-medium">Cold Time</th>
                <th className="py-2 pr-3 font-medium">Gear</th>
                <th className="py-2 pr-3 font-medium">Today</th>
                <th className="py-2 font-medium">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mist-100">
              {workers.map((w) => (
                <tr key={w.id}>
                  <td className="py-3 pr-3">
                    <div className="font-semibold text-ink">{w.full_name}</div>
                    <div className="text-[11px] text-ink-muted">{w.employee_code} · {w.role_title}</div>
                  </td>
                  <td className="py-3 pr-3">
                    <div className="flex flex-wrap gap-1">
                      {w.skills.map((s) => (
                        <span key={s.id} className="rounded-full bg-pastel-ice px-2 py-0.5 text-[10px] font-medium text-frost-600">
                          {s.skill_name.replace(/_/g, " ")}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="py-3 pr-3 tabular-nums text-ink-secondary">
                    {w.current_exposure_min} / {w.max_continuous_exposure_min} min
                  </td>
                  <td className="py-3 pr-3">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${w.ppe_compliance_status === "verified" ? "bg-[#E8F5EE] text-[#2B6B4D]" : "bg-[#FCE8EC] text-[#963042]"}`}>
                      {w.ppe_compliance_status === "verified" ? "Ready" : "Missing"}
                    </span>
                  </td>
                  <td className="py-3 pr-3">
                    <button
                      type="button"
                      onClick={() => toggleAvailability(w)}
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${w.is_available_today ? "bg-pastel-ice text-frost-600" : "bg-mist-100 text-ink-muted"}`}
                    >
                      {w.is_available_today ? "Available" : "Off"}
                    </button>
                  </td>
                  <td className="py-3">
                    <button type="button" onClick={() => setSelectedWorker(w)} className="text-frost-500 font-medium hover:underline">
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {selectedWorker && (
        <div className="frost-card rounded-2xl p-5 flex items-center justify-between text-xs">
          <div>
            <div className="text-sm font-bold text-ink">{selectedWorker.full_name}</div>
            <div className="mt-1 text-ink-secondary">
              Tolerance: <strong className="capitalize">{selectedWorker.cold_tolerance_level}</strong> · Max shift: <strong>{selectedWorker.max_shift_hours}h</strong> · Break: <strong>{selectedWorker.min_rest_minutes} min</strong>
            </div>
          </div>
          <button type="button" onClick={() => setSelectedWorker(null)} className="text-ink-muted hover:text-ink">
            Close
          </button>
        </div>
      )}
    </div>
  );
}
