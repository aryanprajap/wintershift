import React, { useCallback, useEffect, useState } from "react";
import { UserPlus, Users, ShieldCheck } from "lucide-react";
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
    role_title: "Cold-Weather Technician",
    cold_tolerance_level: "standard",
    max_continuous_exposure_min: 60,
    skill_name: "general_winter_ops",
  });

  const loadWorkers = useCallback(async () => {
    if (!selectedSiteId) return;
    setLoading(true);
    setError("");
    try {
      const data = await api.listWorkers(selectedSiteId);
      setWorkers(data);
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
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Users className="h-5 w-5 text-sky-400" /> Workforce &amp; Certifications
          </h1>
          <p className="text-xs text-slate-400">Manage site crew availability, PPE compliance, cold tolerance, and skills.</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
        >
          <UserPlus className="h-4 w-4" /> Add Worker
        </button>
      </div>

      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}

      {showCreate && (
        <form onSubmit={handleCreate} className="frost-card rounded-2xl p-5 grid sm:grid-cols-3 gap-3">
          <input required placeholder="Code (e.g. WS-109)" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white" />
          <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white" />
          <input type="email" placeholder="Portal Email (optional)" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white" />
          <input placeholder="Role Title" value={form.role_title} onChange={(e) => setForm({ ...form, role_title: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white" />
          <input placeholder="Primary Skill (e.g. crane_rigging)" value={form.skill_name} onChange={(e) => setForm({ ...form, skill_name: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white" />
          <select value={form.cold_tolerance_level} onChange={(e) => setForm({ ...form, cold_tolerance_level: e.target.value })} className="rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-xs text-white">
            <option value="low">Cold Tolerance: Low</option>
            <option value="standard">Cold Tolerance: Standard</option>
            <option value="high">Cold Tolerance: High</option>
          </select>
          <button type="submit" className="sm:col-span-3 rounded-xl bg-emerald-500 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400">
            Save Worker &amp; Auto-Create Availability Windows
          </button>
        </form>
      )}

      <div className="frost-card rounded-2xl p-4 overflow-x-auto">
        {loading ? (
          <p className="text-xs text-slate-400">Loading workforce...</p>
        ) : workers.length === 0 ? (
          <p className="text-xs text-slate-400">No workers assigned to this site yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">Worker</th>
                <th className="py-2 pr-3">Skills</th>
                <th className="py-2 pr-3">Exposure</th>
                <th className="py-2 pr-3">PPE</th>
                <th className="py-2 pr-3">Availability</th>
                <th className="py-2">Profile</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {workers.map((w) => (
                <tr key={w.id}>
                  <td className="py-2.5 pr-3">
                    <div className="font-semibold text-white">{w.full_name}</div>
                    <div className="text-[11px] text-slate-400">{w.employee_code} • {w.role_title}</div>
                  </td>
                  <td className="py-2.5 pr-3">
                    <div className="flex flex-wrap gap-1">
                      {w.skills.map((s) => (
                        <span key={s.id} className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-sky-300">
                          {s.skill_name}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="py-2.5 pr-3 font-mono">
                    {w.current_exposure_min}/{w.max_continuous_exposure_min} min
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${w.ppe_compliance_status === "verified" ? "bg-emerald-500/20 text-emerald-300" : "bg-red-500/20 text-red-300"}`}>
                      {w.ppe_compliance_status.toUpperCase()}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3">
                    <button
                      type="button"
                      onClick={() => toggleAvailability(w)}
                      className={`rounded-lg px-2 py-1 text-[11px] font-semibold ${w.is_available_today ? "bg-sky-500/20 text-sky-300" : "bg-slate-800 text-slate-400"}`}
                    >
                      {w.is_available_today ? "Available" : "Off-Shift"}
                    </button>
                  </td>
                  <td className="py-2.5">
                    <button type="button" onClick={() => setSelectedWorker(w)} className="text-sky-400 hover:underline">
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {selectedWorker && (
        <div className="frost-card rounded-2xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-sky-400" />
              Worker Profile: {selectedWorker.full_name} ({selectedWorker.employee_code})
            </h3>
            <button type="button" onClick={() => setSelectedWorker(null)} className="text-xs text-slate-400 hover:text-white">Close</button>
          </div>
          <p className="text-xs text-slate-300">
            Cold Tolerance: <strong>{selectedWorker.cold_tolerance_level}</strong> • Max Shift: <strong>{selectedWorker.max_shift_hours}h</strong> • Min Rest: <strong>{selectedWorker.min_rest_minutes} min</strong> • Protection Hold: <strong>{selectedWorker.protection_restricted ? "YES" : "NO"}</strong>
          </p>
        </div>
      )}
    </div>
  );
}
