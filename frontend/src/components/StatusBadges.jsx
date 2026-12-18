import React from "react";
import { ShieldAlert, Info } from "lucide-react";
import { DATA_SOURCE_STYLES, RISK_STYLES } from "../utils/formatters";

export function RiskBadge({ band = "low", score = null }) {
  const key = String(band || "low").toLowerCase();
  const st = RISK_STYLES[key] || RISK_STYLES.low;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${st.bg} ${st.text} ${st.border}`}>
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: st.hex }} />
      {key.toUpperCase()}
      {score !== null && score !== undefined ? ` (${Number(score).toFixed(0)})` : ""}
    </span>
  );
}

export function DataSourceBadge({ source = "demo" }) {
  const key = String(source || "demo").toLowerCase();
  const st = DATA_SOURCE_STYLES[key] || DATA_SOURCE_STYLES.demo;
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[11px] font-medium ${st.bg}`}>
      {st.label}
    </span>
  );
}

const CYCLE_STEPS = [
  "OBSERVE",
  "PREDICT",
  "VALIDATE",
  "OPTIMIZE",
  "COMMUNICATE",
  "PROTECT",
  "REASSESS",
];

export function OperationalCycleBar({ activeStep = "OBSERVE" }) {
  return (
    <div className="frost-card rounded-xl p-3">
      <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
        <span className="font-semibold uppercase tracking-wider text-sky-300">
          WinterShift Operational Cycle
        </span>
        <span className="font-mono text-[11px]">Predict. Optimize. Protect.</span>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {CYCLE_STEPS.map((step, idx) => {
          const isActive = step === activeStep;
          return (
            <React.Fragment key={step}>
              <span
                className={`rounded-md px-2.5 py-1 font-mono text-xs font-semibold transition ${
                  isActive
                    ? "bg-sky-500 text-slate-950 shadow-sm shadow-sky-400/40"
                    : "bg-arctic-800 text-slate-300 border border-slate-700/70"
                }`}
              >
                {step}
              </span>
              {idx < CYCLE_STEPS.length - 1 && <span className="text-slate-600">→</span>}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}

export function PrototypeDisclaimerBanner({ protectionActive = false }) {
  return (
    <div className="flex flex-col gap-2">
      {protectionActive && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/50 bg-red-500/15 px-3 py-2 text-xs text-red-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-red-400" />
          <span>
            <strong>PROTECTION MODE ACTIVE:</strong> Safety rule violations triggered automatic restrictions. Hard safety limits cannot be overridden for productivity.
          </span>
        </div>
      )}
      <div className="flex items-center gap-2 rounded-lg border border-sky-500/20 bg-sky-950/30 px-3 py-1.5 text-[11px] text-slate-300">
        <Info className="h-3.5 w-3.5 shrink-0 text-sky-400" />
        <span>
          Prototype Decision-Support Platform: Configurable risk bands &amp; synthetic ML models assist safety teams and never replace certified workplace safety officers.
        </span>
      </div>
    </div>
  );
}
