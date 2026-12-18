import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  CloudSnow,
  Users,
  MapPinned,
  Activity,
  CalendarCog,
  ShieldAlert,
  BellRing,
  Mic,
  FileBarChart2,
  Settings,
  LogOut,
  Snowflake,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { PrototypeDisclaimerBanner, RiskBadge } from "../components/StatusBadges";

const NAV_ITEMS = [
  { to: "/manager", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/manager/weather", label: "Weather Intel", icon: CloudSnow },
  { to: "/manager/workforce", label: "Workforce", icon: Users },
  { to: "/manager/sites-tasks", label: "Sites & Tasks", icon: MapPinned },
  { to: "/manager/risk", label: "Risk & ML", icon: Activity },
  { to: "/manager/optimization", label: "Optimization", icon: CalendarCog },
  { to: "/manager/protection", label: "Protection & PPE", icon: ShieldAlert },
  { to: "/manager/incidents", label: "Incidents & Alerts", icon: BellRing },
  { to: "/manager/copilot", label: "Voice Copilot", icon: Mic },
  { to: "/manager/reports", label: "Reports & AWS", icon: FileBarChart2 },
  { to: "/manager/settings", label: "Settings & Profile", icon: Settings },
];

export function ManagerLayout() {
  const { user, sites, selectedSiteId, setSelectedSiteId, logout, backendError } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeSite = sites.find((s) => s.id === selectedSiteId) || sites[0];

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-arctic-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-slate-800/80 bg-arctic-900/95 backdrop-blur transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
          <div className="flex items-center gap-2">
            <Snowflake className="h-6 w-6 text-sky-400" />
            <div>
              <div className="text-sm font-bold tracking-wide text-white">WinterShift</div>
              <div className="text-[10px] font-mono text-sky-400">MANAGER OPERATIONS</div>
            </div>
          </div>
          <button type="button" onClick={() => setMobileOpen(false)} className="lg:hidden text-slate-400">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="p-3 space-y-1 overflow-y-auto h-[calc(100vh-8.5rem)]">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-sky-500/20 text-sky-300 border border-sky-500/30"
                    : "text-slate-300 hover:bg-arctic-800 hover:text-white"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-3">
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-300 hover:border-rose-500/60 hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" /> Sign Out ({user?.full_name?.split(" ")[0]})
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-arctic-950/90 backdrop-blur px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-slate-700 p-2 text-slate-300 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400">Active Work Site</label>
                <select
                  value={selectedSiteId || ""}
                  onChange={(e) => setSelectedSiteId(Number(e.target.value))}
                  className="rounded-lg border border-slate-700 bg-arctic-900 px-3 py-1 text-sm font-semibold text-white focus:border-sky-400 focus:outline-none"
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

            {activeSite && (
              <div className="flex items-center gap-2">
                <RiskBadge band={activeSite.latest_risk_band} score={activeSite.latest_risk_score} />
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                    activeSite.protection_mode_active
                      ? "border-red-500/50 bg-red-500/20 text-red-300"
                      : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  }`}
                >
                  Protection: {activeSite.protection_mode_active ? "ACTIVE" : "STANDBY"}
                </span>
              </div>
            )}
          </div>
          {backendError && (
            <div className="mt-2 rounded-lg border border-red-500/40 bg-red-500/15 px-3 py-2 text-xs text-red-200">
              {backendError}
            </div>
          )}
          <div className="mt-2">
            <PrototypeDisclaimerBanner protectionActive={Boolean(activeSite?.protection_mode_active)} />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
