export const RISK_STYLES = {
  low: {
    bg: "bg-[#E8F5EE]",
    text: "text-[#2B6B4D]",
    border: "border-[#BFE2CF]",
    hex: "#3D8B68",
    label: "Low",
  },
  moderate: {
    bg: "bg-[#FEF6E4]",
    text: "text-[#8A5E14]",
    border: "border-[#F4DEAB]",
    hex: "#C68B2C",
    label: "Moderate",
  },
  high: {
    bg: "bg-[#FDEEE4]",
    text: "text-[#9A4D21]",
    border: "border-[#F5CDB4]",
    hex: "#CC6E38",
    label: "High",
  },
  critical: {
    bg: "bg-[#FCE8EC]",
    text: "text-[#963042]",
    border: "border-[#F2C0CA]",
    hex: "#C24B5F",
    label: "Critical",
  },
};

export const DATA_SOURCE_STYLES = {
  live: { bg: "bg-[#E8F5EE] text-[#2B6B4D] border-[#BFE2CF]", label: "Live" },
  cached: { bg: "bg-[#F1F5FA] text-[#526074] border-[#DCE4EF]", label: "Cached" },
  demo: { bg: "bg-[#F0EDFA] text-[#53468F] border-[#D7CEF0]", label: "Demo" },
  simulated: { bg: "bg-[#FCE8EC] text-[#963042] border-[#F2C0CA]", label: "Simulated" },
};

export function formatHour(hour) {
  const h = Number(hour) % 24;
  return `${String(h).padStart(2, "0")}:00`;
}

export function formatTimeWindow(startHour, endHour) {
  const fmt = (h) => {
    const val = Number(h) % 24;
    const period = val >= 12 ? "PM" : "AM";
    const h12 = val % 12 === 0 ? 12 : val % 12;
    return `${h12}:00 ${period}`;
  };
  return `${fmt(startHour)} – ${fmt(endHour)}`;
}

export function formatTimestamp(ts) {
  if (!ts) return "—";
  try {
    return new Date(ts).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return String(ts);
  }
}

export function extractErrorMessage(err, fallback = "Something went wrong. Please try again.") {
  return err?.response?.data?.detail || err?.message || fallback;
}
