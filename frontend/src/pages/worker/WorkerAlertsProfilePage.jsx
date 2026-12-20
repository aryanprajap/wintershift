import React, { useCallback, useEffect, useState } from "react";
import { MessageSquare, User, Check, Trash2, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

export function WorkerAlertsProfilePage() {
  const { user } = useAuth();
  const [alerts, setAlerts] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [worker, setWorker] = useState(null);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [al, notif, wList] = await Promise.all([
        api.listAlerts(null, false),
        api.listNotifications(false),
        api.listWorkers(),
      ]);
      setAlerts(al);
      setNotifications(notif);
      setWorker(wList[0]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 6000);
    return () => clearInterval(timer);
  }, [loadData]);

  const handleClearOld = async () => {
    setError("");
    setFeedback("");
    try {
      const res = await api.clearOldMessages();
      const total = (res.cleared_alerts || 0) + (res.cleared_notifications || 0);
      setFeedback(total > 0 ? `Cleared ${total} old message(s).` : "No old read messages to clear.");
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const hasAny = alerts.length > 0 || notifications.length > 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-lg font-bold text-ink flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-frost-500" /> Important Messages
        </h1>
        {hasAny && (
          <button
            type="button"
            onClick={handleClearOld}
            className="inline-flex items-center gap-1.5 rounded-xl border border-mist-200 bg-white px-3 py-1.5 text-xs font-medium text-ink-secondary hover:bg-mist-100"
          >
            <Trash2 className="h-3.5 w-3.5" /> Clear Old Messages
          </button>
        )}
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {feedback && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{feedback}</div>}

      <div className="frost-card rounded-2xl p-4 space-y-2.5 text-xs">
        <h2 className="text-sm font-bold text-ink">Updates from Your Manager</h2>
        {!hasAny ? (
          <p className="text-ink-muted py-4 text-center">You're all caught up — no messages right now.</p>
        ) : (
          <>
            {alerts.map((a) => (
              <div key={`a-${a.id}`} className="frost-surface rounded-xl p-3.5 space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-ink">{a.title}</div>
                    <div className="text-[10px] text-ink-muted">{formatTimestamp(a.created_at)}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => api.clearAlert(a.id).then(loadData)}
                    className="text-ink-muted hover:text-[#963042]"
                    title="Clear message"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-ink-secondary">{a.message}</p>
                {!a.is_acknowledged ? (
                  <button
                    type="button"
                    onClick={() => api.acknowledgeAlert(a.id).then(loadData)}
                    className="inline-flex items-center gap-1 rounded-lg bg-pastel-ice border border-frost-200 px-2.5 py-1 text-[11px] font-semibold text-frost-600"
                  >
                    <Check className="h-3 w-3" /> Got it
                  </button>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#2B6B4D]">
                    <Check className="h-3 w-3" /> Seen
                  </span>
                )}
              </div>
            ))}
            {notifications.map((n) => (
              <div key={`n-${n.id}`} className="frost-surface rounded-xl p-3.5 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-ink">{n.title}</div>
                  <button
                    type="button"
                    onClick={() => api.clearNotification(n.id).then(loadData)}
                    className="text-ink-muted hover:text-[#963042]"
                    title="Clear message"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-ink-secondary">{n.body}</p>
                <div className="text-[10px] text-ink-muted">{formatTimestamp(n.created_at)}</div>
              </div>
            ))}
          </>
        )}
      </div>

      {worker && (
        <div className="frost-card rounded-2xl p-4 space-y-1.5 text-xs">
          <h2 className="text-sm font-bold text-ink flex items-center gap-2">
            <User className="h-4 w-4 text-frost-500" /> {worker.full_name}
          </h2>
          <p className="text-ink-secondary">{worker.role_title} · {user?.email}</p>
          {user?.manager_name && (
            <p className="text-ink-secondary">Manager: <strong className="text-ink">{user.manager_name}</strong></p>
          )}
          <div className="flex flex-wrap gap-1.5 pt-1">
            {worker.skills?.map((s) => (
              <span key={s.id} className="rounded-full bg-pastel-ice px-2.5 py-0.5 text-[10px] font-medium text-frost-600">
                {s.skill_name.replace(/_/g, " ")}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
