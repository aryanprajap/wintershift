import React from "react";
import { ShieldAlert } from "lucide-react";
import { DATA_SOURCE_STYLES, RISK_STYLES } from "../utils/formatters";

export function RiskBadge({ band = "low", score = null }) {
  const key = String(band || "low").toLowerCase();
  const st = RISK_STYLES[key] || RISK_STYLES.low;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tabular-nums ${st.bg} ${st.text} ${st.border}`}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: st.hex }} />
      {st.label.toUpperCase()}
      {score !== null && score !== undefined ? ` (${Number(score).toFixed(0)})` : ""}
    </span>
  );
}

export function DataSourceBadge({ source = "demo" }) {
  const key = String(source || "demo").toLowerCase();
  const st = DATA_SOURCE_STYLES[key] || DATA_SOURCE_STYLES.demo;
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${st.bg}`}>
      {st.label}
    </span>
  );
}

const CYCLE_STEPS = ["OBSERVE", "PREDICT", "VALIDATE", "OPTIMIZE", "COMMUNICATE", "PROTECT", "REASSESS"];

export function OperationalCycleBar({ activeStep = "OBSERVE" }) {
  return (
    <div className="frost-card rounded-2xl p-3.5">
      <div className="mb-2 flex items-center justify-between text-xs text-ink-muted">
        <span className="font-semibold tracking-wide text-frost-500">FrostIQ Safety Flow</span>
        <span className="text-[11px]">Predict · Optimize · Protect</span>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {CYCLE_STEPS.map((step, idx) => {
          const isActive = step === activeStep;
          return (
            <React.Fragment key={step}>
              <span
                className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                  isActive
                    ? "bg-frost-500 text-white shadow-sm"
                    : "bg-pastel-ice text-ink-secondary border border-mist-200"
                }`}
              >
                {step}
              </span>
              {idx < CYCLE_STEPS.length - 1 && <span className="text-mist-300 text-xs">→</span>}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}

export function PrototypeDisclaimerBanner({ protectionActive = false }) {
  if (!protectionActive) return null;
  return (
    <div className="flex items-center gap-2 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] px-3.5 py-2 text-xs text-[#862B3D]">
      <ShieldAlert className="h-4 w-4 shrink-0 text-[#C24B5F]" />
      <span>
        <strong>Safety Hold Active:</strong> Outdoor work is paused where winter conditions or missing gear create risk.
      </span>
    </div>
  );
}
