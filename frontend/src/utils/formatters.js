export const RISK_STYLES = {
  low: {
    bg: "bg-emerald-500/15",
    text: "text-emerald-300",
    border: "border-emerald-500/40",
    hex: "#22C55E",
    label: "LOW (0-24)",
  },
  moderate: {
    bg: "bg-amber-500/15",
    text: "text-amber-300",
    border: "border-amber-500/40",
    hex: "#F59E0B",
    label: "MODERATE (25-49)",
  },
  high: {
    bg: "bg-orange-500/15",
    text: "text-orange-300",
    border: "border-orange-500/40",
    hex: "#F97316",
    label: "HIGH (50-74)",
  },
  critical: {
    bg: "bg-red-500/20",
    text: "text-red-300",
    border: "border-red-500/50",
    hex: "#EF4444",
    label: "CRITICAL (75-100)",
  },
};

export const DATA_SOURCE_STYLES = {
  live: { bg: "bg-sky-500/20 text-sky-300 border-sky-400/40", label: "LIVE API" },
  cached: { bg: "bg-slate-500/20 text-slate-300 border-slate-400/40", label: "CACHED" },
  demo: { bg: "bg-indigo-500/20 text-indigo-300 border-indigo-400/40", label: "DEMO SEED" },
  simulated: { bg: "bg-rose-500/20 text-rose-300 border-rose-400/50", label: "SIMULATED SCENARIO" },
};

export function formatHour(hour) {
  const h = Number(hour) % 24;
  return `${String(h).padStart(2, "0")}:00`;
}

export function formatTimestamp(ts) {
  if (!ts) return "—";
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return String(ts);
  }
}

export function extractErrorMessage(err, fallback = "Operation failed. Please check connection and retry.") {
  return err?.response?.data?.detail || err?.message || fallback;
}
