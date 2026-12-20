import React, { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  CloudSnow,
  Users,
  MapPinned,
  Activity,
  CalendarClock,
  ShieldCheck,
  BellRing,
  Mic,
  Settings,
  LogOut,
  Snowflake,
  Menu,
  X,
  Volume2,
  VolumeX,
  Send,
  Check,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import { PrototypeDisclaimerBanner, RiskBadge } from "../components/StatusBadges";
import { formatTimestamp } from "../utils/formatters";
import { playAlertChime, unlockAlertAudio } from "../utils/notificationSound";

const NAV_ITEMS = [
  { to: "/manager", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/manager/weather", label: "Weather", icon: CloudSnow },
  { to: "/manager/workforce", label: "Workforce", icon: Users },
  { to: "/manager/sites-tasks", label: "Sites & Tasks", icon: MapPinned },
  { to: "/manager/risk", label: "Risk Overview", icon: Activity },
  { to: "/manager/optimization", label: "Smart Schedule", icon: CalendarClock },
  { to: "/manager/protection", label: "Safety & PPE", icon: ShieldCheck },
  { to: "/manager/incidents", label: "Incidents", icon: BellRing, badge: true },
  { to: "/manager/copilot", label: "Voice Assistant", icon: Mic },
  { to: "/manager/settings", label: "Settings", icon: Settings },
];

export function ManagerLayout() {
  const { user, sites, selectedSiteId, setSelectedSiteId, logout, backendError } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const [unreadCount, setUnreadCount] = useState(0);
  const [popupAlert, setPopupAlert] = useState(null);
  const [replyText, setReplyText] = useState("");
  const [replyBusy, setReplyBusy] = useState(false);

  const seenAlertIdsRef = useRef(new Set());
  const initializedRef = useRef(false);

  const activeSite = sites.find((s) => s.id === selectedSiteId) || sites[0];

  // Unlock Web Audio on first user interaction so alert chimes work reliably
  useEffect(() => {
    const onFirstClick = () => {
      unlockAlertAudio();
      window.removeEventListener("pointerdown", onFirstClick);
    };
    window.addEventListener("pointerdown", onFirstClick);
    return () => window.removeEventListener("pointerdown", onFirstClick);
  }, []);

  const pollAlerts = useCallback(async () => {
    try {
      const list = await api.listAlerts(null, false);
      const mgrAlerts = (list || []).filter(
        (a) => a.target_role === "manager" && !a.is_acknowledged && !a.is_cleared
      );
      setUnreadCount(mgrAlerts.length);

      if (!initializedRef.current) {
        mgrAlerts.forEach((a) => seenAlertIdsRef.current.add(a.id));
        initializedRef.current = true;
        return;
      }

      const freshUrgent = mgrAlerts.find(
        (a) =>
          !seenAlertIdsRef.current.has(a.id) &&
          (a.alert_type === "assistance" ||
            a.alert_type === "missing_ppe" ||
            a.severity === "critical" ||
            a.severity === "high")
      );
      mgrAlerts.forEach((a) => seenAlertIdsRef.current.add(a.id));

      if (freshUrgent) {
        setPopupAlert(freshUrgent);
        setReplyText("");
        if (soundEnabled) {
          playAlertChime(freshUrgent.severity === "critical" || freshUrgent.alert_type === "assistance");
        }
      }
    } catch {
      // silent background polling
    }
  }, [soundEnabled]);

  useEffect(() => {
    pollAlerts();
    const timer = setInterval(pollAlerts, 5000);
    return () => clearInterval(timer);
  }, [pollAlerts]);

  const handleAckPopup = async () => {
    if (!popupAlert) return;
    try {
      await api.acknowledgeAlert(popupAlert.id);
      setPopupAlert(null);
      pollAlerts();
    } catch {
      setPopupAlert(null);
    }
  };

  const handleReplyPopup = async (e) => {
    e.preventDefault();
    if (!popupAlert || !replyText.trim()) return;
    setReplyBusy(true);
    try {
      await api.respondToAlert(popupAlert.id, replyText.trim(), true);
      setReplyText("");
      setPopupAlert(null);
      pollAlerts();
    } finally {
      setReplyBusy(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-canvas text-ink flex">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/20 backdrop-blur-[1px] lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-mist-200 bg-white flex flex-col transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-mist-200 px-5">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-frost-500 text-white flex items-center justify-center shadow-sm">
              <Snowflake className="h-4.5 w-4.5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-ink">FrostIQ</div>
              <div className="text-[10px] font-medium text-ink-muted">Manager Workspace</div>
            </div>
          </div>
          <button type="button" onClick={() => setMobileOpen(false)} className="lg:hidden text-ink-muted">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-xl px-3 py-2.5 text-[13px] font-medium transition ${
                  isActive
                    ? "bg-pastel-ice text-frost-600 font-semibold"
                    : "text-ink-secondary hover:bg-mist-100 hover:text-ink"
                }`
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </span>
              {badge && unreadCount > 0 && (
                <span className="rounded-full bg-[#C24B5F] px-2 py-0.5 text-[10px] font-bold text-white tabular-nums">
                  {unreadCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-mist-200 p-3 space-y-2">
          <div className="px-2 py-1">
            <div className="text-xs font-semibold text-ink truncate">{user?.full_name}</div>
            <div className="text-[11px] text-ink-muted capitalize">{user?.role}</div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-mist-200 bg-mist-50 px-3 py-2 text-xs font-medium text-ink-secondary hover:border-[#F2C0CA] hover:bg-[#FCE8EC] hover:text-[#862B3D] transition"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 border-b border-mist-200 bg-white/90 backdrop-blur px-4 sm:px-6 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-xl border border-mist-200 p-2 text-ink-secondary lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                  Active Site
                </label>
                <select
                  value={selectedSiteId || ""}
                  onChange={(e) => setSelectedSiteId(Number(e.target.value))}
                  className="mt-0.5 frost-input px-3 py-1 text-sm font-semibold"
                >
                  {sites.length === 0 ? (
                    <option value="">No sites yet</option>
                  ) : (
                    sites.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.code})
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  unlockAlertAudio();
                  setSoundEnabled((v) => !v);
                }}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
                  soundEnabled
                    ? "border-[#BFE2CF] bg-[#E8F5EE] text-[#2B6B4D]"
                    : "border-mist-200 bg-mist-100 text-ink-muted"
                }`}
                title={soundEnabled ? "Sound alerts on" : "Sound alerts muted"}
              >
                {soundEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{soundEnabled ? "Sound On" : "Muted"}</span>
              </button>

              {activeSite && (
                <>
                  <RiskBadge band={activeSite.latest_risk_band} score={activeSite.latest_risk_score} />
                  <span
                    className={`hidden sm:inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                      activeSite.protection_mode_active
                        ? "border-[#F2C0CA] bg-[#FCE8EC] text-[#963042]"
                        : "border-[#BFE2CF] bg-[#E8F5EE] text-[#2B6B4D]"
                    }`}
                  >
                    {activeSite.protection_mode_active ? "Hold Active" : "Clear"}
                  </span>
                </>
              )}
            </div>
          </div>

          {backendError && (
            <div className="mt-2 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] px-3 py-2 text-xs text-[#862B3D]">
              {backendError}
            </div>
          )}
          {activeSite?.protection_mode_active && (
            <div className="mt-2">
              <PrototypeDisclaimerBanner protectionActive />
            </div>
          )}
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Real-time Worker Assistance / Urgent Alert Popup */}
      {popupAlert && (
        <div className="fixed bottom-5 right-5 z-50 w-[min(92vw,400px)] rounded-2xl border border-[#F2C0CA] bg-white shadow-pop overflow-hidden">
          <div className="flex items-center justify-between bg-[#FCE8EC] px-4 py-3 border-b border-[#F2C0CA]">
            <div className="flex items-center gap-2 text-[#963042]">
              <BellRing className="h-4 w-4 animate-bounce" />
              <span className="text-xs font-bold uppercase tracking-wide">
                {popupAlert.alert_type === "assistance" ? "Worker Needs Help" : "Urgent Site Alert"}
              </span>
            </div>
            <button type="button" onClick={() => setPopupAlert(null)} className="text-[#963042]/70 hover:text-[#963042]">
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="p-4 space-y-3">
            <div>
              <div className="text-sm font-bold text-ink">{popupAlert.title}</div>
              <p className="mt-1 text-xs text-ink-secondary">{popupAlert.message}</p>
              <div className="mt-1 text-[10px] text-ink-muted">{formatTimestamp(popupAlert.created_at)}</div>
            </div>
            <form onSubmit={handleReplyPopup} className="flex gap-2">
              <input
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder="Send quick reply to worker..."
                className="frost-input flex-1 px-3 py-1.5 text-xs"
              />
              <button
                type="submit"
                disabled={replyBusy || !replyText.trim()}
                className="inline-flex items-center gap-1 rounded-xl bg-frost-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-frost-600 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" /> Reply
              </button>
            </form>
            <div className="flex justify-between items-center pt-1">
              <button
                type="button"
                onClick={() => {
                  setPopupAlert(null);
                  navigate("/manager/incidents");
                }}
                className="text-xs font-medium text-frost-500 hover:underline"
              >
                Open Incidents
              </button>
              <button
                type="button"
                onClick={handleAckPopup}
                className="inline-flex items-center gap-1 rounded-lg bg-[#E8F5EE] border border-[#BFE2CF] px-3 py-1 text-xs font-semibold text-[#2B6B4D]"
              >
                <Check className="h-3.5 w-3.5" /> Acknowledge
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
