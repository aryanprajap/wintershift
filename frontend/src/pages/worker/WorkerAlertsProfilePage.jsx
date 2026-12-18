import React, { useCallback, useEffect, useState } from "react";
import { Bell, User } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function WorkerAlertsProfilePage() {
  const { user } = useAuth();
  const [alerts, setAlerts] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [worker, setWorker] = useState(null);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [al, notif, wList] = await Promise.all([api.listAlerts(), api.listNotifications(), api.listWorkers()]);
      setAlerts(al);
      setNotifications(notif);
      setWorker(wList[0]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-white flex items-center gap-2">
        <Bell className="h-5 w-5 text-sky-400" /> Alerts &amp; Personal Profile
      </h1>
      {error && <div className="rounded-xl border border-red-500/40 bg-red-500/15 p-3 text-xs text-red-200">{error}</div>}

      {worker && (
        <div className="frost-card rounded-2xl p-4 space-y-2 text-xs">
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <User className="h-4 w-4 text-sky-400" /> {worker.full_name} ({worker.employee_code})
          </h2>
          <p className="text-slate-300">Role: {worker.role_title} • Email: {user?.email}</p>
          <p className="text-slate-300">Cold Tolerance: <strong>{worker.cold_tolerance_level}</strong> • Max Shift: {worker.max_shift_hours}h</p>
          <div className="flex flex-wrap gap-1 pt-1">
            {worker.skills?.map((s) => (
              <span key={s.id} className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-sky-300">
                {s.skill_name} ({s.certification_code})
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="frost-card rounded-2xl p-4 space-y-2.5 text-xs">
        <h2 className="text-sm font-bold text-white">Safety Alerts &amp; Notifications</h2>
        {alerts.length === 0 && notifications.length === 0 ? (
          <p className="text-slate-400">No active alerts or notifications.</p>
        ) : (
          <>
            {alerts.map((a) => (
              <div key={`a-${a.id}`} className="rounded-xl border border-slate-800 bg-arctic-950 p-3 space-y-1">
                <div className="flex justify-between font-semibold text-white">
                  <span>{a.title}</span>
                  <span className="text-[10px] uppercase text-amber-300">{a.severity}</span>
                </div>
                <p className="text-slate-300">{a.message}</p>
                {!a.is_acknowledged && (
                  <button
                    type="button"
                    onClick={() => api.acknowledgeAlert(a.id).then(loadData)}
                    className="rounded bg-sky-500/20 px-2.5 py-1 text-[11px] font-semibold text-sky-300"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            ))}
            {notifications.map((n) => (
              <div key={`n-${n.id}`} className="rounded-xl border border-slate-800 bg-arctic-950 p-3">
                <div className="font-semibold text-slate-200">{n.title}</div>
                <p className="text-slate-400">{n.body}</p>
                <div className="text-[10px] text-slate-500 mt-1">{formatTimestamp(n.created_at)}</div>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}
