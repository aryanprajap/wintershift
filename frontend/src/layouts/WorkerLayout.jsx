import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Home,
  ClipboardList,
  HardHat,
  ThermometerSnowflake,
  AlertOctagon,
  Mic,
  Bell,
  LogOut,
  Snowflake,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { PrototypeDisclaimerBanner } from "../components/StatusBadges";

const WORKER_TABS = [
  { to: "/worker", label: "Shift", icon: Home, end: true },
  { to: "/worker/tasks", label: "Tasks", icon: ClipboardList },
  { to: "/worker/ppe", label: "PPE", icon: HardHat },
  { to: "/worker/breaks", label: "Breaks", icon: ThermometerSnowflake },
  { to: "/worker/hazard", label: "Hazard", icon: AlertOctagon },
  { to: "/worker/copilot", label: "Copilot", icon: Mic },
  { to: "/worker/alerts", label: "Alerts", icon: Bell },
];

export function WorkerLayout() {
  const { user, sites, logout, backendError } = useAuth();
  const navigate = useNavigate();
  const site = sites[0];

  return (
    <div className="min-h-screen bg-arctic-950 text-slate-100 pb-20 sm:pb-6">
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-arctic-900/95 backdrop-blur px-4 py-3">
        <div className="max-w-3xl mx-auto flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Snowflake className="h-5 w-5 text-sky-400" />
            <div>
              <div className="text-sm font-bold text-white">WinterShift Worker</div>
              <div className="text-[11px] text-slate-400">
                {user?.full_name} {site ? `• ${site.name}` : ""}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:border-rose-500"
          >
            <LogOut className="h-3.5 w-3.5" /> Out
          </button>
        </div>

        <div className="max-w-3xl mx-auto mt-2">
          {backendError && (
            <div className="mb-2 rounded-lg border border-red-500/40 bg-red-500/15 p-2 text-xs text-red-200">
              {backendError}
            </div>
          )}
          <PrototypeDisclaimerBanner protectionActive={Boolean(site?.protection_mode_active)} />
        </div>

        {/* Desktop horizontal tabs */}
        <nav className="hidden sm:flex max-w-3xl mx-auto mt-3 gap-1.5 overflow-x-auto">
          {WORKER_TABS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  isActive
                    ? "bg-sky-500 text-slate-950"
                    : "bg-arctic-800 text-slate-300 hover:text-white"
                }`
              }
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </NavLink>
          ))}
        </nav>
      </header>

      <main className="max-w-3xl mx-auto p-4">
        <Outlet />
      </main>

      {/* Mobile-first bottom navigation bar */}
      <nav className="sm:hidden fixed bottom-0 inset-x-0 z-40 border-t border-slate-800 bg-arctic-900/95 backdrop-blur grid grid-cols-7">
        {WORKER_TABS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-2 text-[10px] font-medium ${
                isActive ? "text-sky-400" : "text-slate-400"
              }`
            }
          >
            <Icon className="h-4 w-4 mb-0.5" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
