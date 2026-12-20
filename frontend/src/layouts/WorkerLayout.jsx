import React, { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Home,
  ClipboardList,
  HardHat,
  ThermometerSnowflake,
  AlertCircle,
  Mic,
  MessageSquare,
  LogOut,
  Snowflake,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import { PrototypeDisclaimerBanner } from "../components/StatusBadges";
import { playAlertChime, unlockAlertAudio } from "../utils/notificationSound";

const WORKER_TABS = [
  { to: "/worker", label: "Shift", icon: Home, end: true },
  { to: "/worker/tasks", label: "Tasks", icon: ClipboardList },
  { to: "/worker/ppe", label: "Gear", icon: HardHat },
  { to: "/worker/breaks", label: "Breaks", icon: ThermometerSnowflake },
  { to: "/worker/hazard", label: "Hazard", icon: AlertCircle },
  { to: "/worker/copilot", label: "Assistant", icon: Mic },
  { to: "/worker/alerts", label: "Messages", icon: MessageSquare, badge: true },
];

export function WorkerLayout() {
  const { user, sites, logout, backendError } = useAuth();
  const navigate = useNavigate();
  const site = sites[0];

  const [unreadCount, setUnreadCount] = useState(0);
  const [incomingToast, setIncomingToast] = useState(null);
  const seenIdsRef = useRef(new Set());
  const readyRef = useRef(false);

  useEffect(() => {
    const unlock = () => {
      unlockAlertAudio();
      window.removeEventListener("pointerdown", unlock);
    };
    window.addEventListener("pointerdown", unlock);
    return () => window.removeEventListener("pointerdown", unlock);
  }, []);

  const pollMessages = useCallback(async () => {
    try {
      const [al, notif] = await Promise.all([api.listAlerts(null, false), api.listNotifications(false)]);
      const unreadAl = (al || []).filter((a) => !a.is_acknowledged && !a.is_cleared);
      const unreadNo = (notif || []).filter((n) => !n.is_read && !n.is_cleared);
      setUnreadCount(unreadAl.length + unreadNo.length);

      if (!readyRef.current) {
        unreadAl.forEach((a) => seenIdsRef.current.add(`a-${a.id}`));
        unreadNo.forEach((n) => seenIdsRef.current.add(`n-${n.id}`));
        readyRef.current = true;
        return;
      }

      const freshAlert = unreadAl.find((a) => !seenIdsRef.current.has(`a-${a.id}`));
      unreadAl.forEach((a) => seenIdsRef.current.add(`a-${a.id}`));
      unreadNo.forEach((n) => seenIdsRef.current.add(`n-${n.id}`));

      if (freshAlert) {
        setIncomingToast({ title: freshAlert.title, body: freshAlert.message });
        playAlertChime(false);
      }
    } catch {
      // silent polling
    }
  }, []);

  useEffect(() => {
    pollMessages();
    const timer = setInterval(pollMessages, 6000);
    return () => clearInterval(timer);
  }, [pollMessages]);

  return (
    <div className="min-h-screen bg-canvas text-ink pb-20 sm:pb-8">
      <header className="sticky top-0 z-20 border-b border-mist-200 bg-white/95 backdrop-blur px-4 py-3">
        <div className="max-w-3xl mx-auto flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-frost-500 text-white flex items-center justify-center shrink-0">
              <Snowflake className="h-4.5 w-4.5" />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-bold text-ink truncate">
                FrostIQ <span className="font-normal text-ink-muted">· {user?.full_name}</span>
              </div>
              <div className="text-[11px] text-ink-muted truncate">
                {site ? site.name : ""}
                {user?.manager_name ? ` · Manager: ${user.manager_name}` : ""}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="inline-flex items-center gap-1 rounded-xl border border-mist-200 bg-mist-50 px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-[#F2C0CA] hover:bg-[#FCE8EC] hover:text-[#862B3D]"
          >
            <LogOut className="h-3.5 w-3.5" /> Out
          </button>
        </div>

        <div className="max-w-3xl mx-auto mt-2">
          {backendError && (
            <div className="mb-2 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-2.5 text-xs text-[#862B3D]">
              {backendError}
            </div>
          )}
          {site?.protection_mode_active && <PrototypeDisclaimerBanner protectionActive />}
        </div>

        {/* Desktop horizontal tabs */}
        <nav className="hidden sm:flex max-w-3xl mx-auto mt-3 gap-1.5 overflow-x-auto">
          {WORKER_TABS.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  isActive
                    ? "bg-frost-500 text-white"
                    : "bg-mist-100 text-ink-secondary hover:bg-pastel-ice hover:text-ink"
                }`
              }
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{label}</span>
              {badge && unreadCount > 0 && (
                <span className="rounded-full bg-[#C24B5F] px-1.5 text-[10px] font-bold text-white tabular-nums">
                  {unreadCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
      </header>

      <main className="max-w-3xl mx-auto p-4">
        <Outlet />
      </main>

      {/* Incoming Manager Reply Toast */}
      {incomingToast && (
        <div className="fixed bottom-20 sm:bottom-5 right-4 z-50 w-[min(92vw,340px)] rounded-2xl border border-frost-200 bg-white shadow-pop p-4 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-frost-600">New Important Message</span>
            <button type="button" onClick={() => setIncomingToast(null)} className="text-ink-muted">
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="text-xs font-bold text-ink">{incomingToast.title}</div>
          <p className="text-xs text-ink-secondary">{incomingToast.body}</p>
          <button
            type="button"
            onClick={() => {
              setIncomingToast(null);
              navigate("/worker/alerts");
            }}
            className="text-xs font-semibold text-frost-500 hover:underline pt-1"
          >
            Open Messages →
          </button>
        </div>
      )}

      {/* Mobile bottom bar */}
      <nav className="sm:hidden fixed bottom-0 inset-x-0 z-30 border-t border-mist-200 bg-white/95 backdrop-blur grid grid-cols-7">
        {WORKER_TABS.map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `relative flex flex-col items-center justify-center py-2 text-[10px] font-medium ${
                isActive ? "text-frost-600 font-semibold" : "text-ink-muted"
              }`
            }
          >
            <Icon className="h-4 w-4 mb-0.5" />
            <span>{label}</span>
            {badge && unreadCount > 0 && (
              <span className="absolute top-1 right-2 h-2 w-2 rounded-full bg-[#C24B5F]" />
            )}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
