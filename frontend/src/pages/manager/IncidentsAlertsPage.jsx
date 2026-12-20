import React, { useCallback, useEffect, useState } from "react";
import { BellRing, Check, Send, Plus, X, Trash2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { extractErrorMessage, formatTimestamp } from "../../utils/formatters";

const INCIDENT_TYPES = [
  { id: "slip_ice", label: "Ice / Slip" },
  { id: "cold_stress", label: "Cold Stress" },
  { id: "missing_ppe", label: "Missing Gear" },
  { id: "machinery", label: "Equipment" },
  { id: "hazard", label: "Other Hazard" },
];

export function IncidentsAlertsPage() {
  const { selectedSiteId } = useAuth();
  const [incidents, setIncidents] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const [replyDrafts, setReplyDrafts] = useState({});
  const [incNotes, setIncNotes] = useState({});

  // Compact 3-step incident drawer
  const [showReport, setShowReport] = useState(false);
  const [step, setStep] = useState(1);
  const [form, setForm] = useState({ incident_type: "slip_ice", severity: "high", title: "", description: "" });

  const loadData = useCallback(async () => {
    if (!selectedSiteId) return;
    setError("");
    try {
      const [inc, al] = await Promise.all([
        api.listIncidents(selectedSiteId),
        api.listAlerts(selectedSiteId, false),
      ]);
      setIncidents(inc);
      setAlerts(al.filter((a) => a.target_role === "manager"));
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedSiteId]);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 6000);
    return () => clearInterval(timer);
  }, [loadData]);

  const handleSubmitIncident = async (e) => {
    e.preventDefault();
    setError("");
    setFeedback("");
    try {
      await api.createIncident({ site_id: selectedSiteId, ...form });
      setForm({ incident_type: "slip_ice", severity: "high", title: "", description: "" });
      setStep(1);
      setShowReport(false);
      setFeedback("Incident logged.");
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleReplyAlert = async (alertId) => {
    const text = (replyDrafts[alertId] || "").trim();
    if (!text) return;
    setError("");
    try {
      await api.respondToAlert(alertId, text, true);
      setReplyDrafts((prev) => ({ ...prev, [alertId]: "" }));
      setFeedback("Reply sent directly to worker.");
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleUpdateIncident = async (incId, status) => {
    setError("");
    try {
      await api.updateIncident(incId, status, incNotes[incId] || undefined);
      setIncNotes((prev) => ({ ...prev, [incId]: "" }));
      setFeedback("Incident updated & worker notified.");
      loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink flex items-center gap-2">
            <BellRing className="h-5 w-5 text-[#CC6E38]" /> Incidents &amp; Requests
          </h1>
          <p className="text-xs text-ink-muted">Respond to worker requests and track site hazards.</p>
        </div>
        <button
          type="button"
          onClick={() => {
            setShowReport((v) => !v);
            setStep(1);
          }}
          className="inline-flex items-center gap-1.5 rounded-xl bg-frost-500 px-4 py-2 text-xs font-semibold text-white hover:bg-frost-600"
        >
          {showReport ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
          {showReport ? "Close Form" : "Report Incident"}
        </button>
      </div>

      {error && <div className="rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-3 text-xs text-[#862B3D]">{error}</div>}
      {feedback && <div className="rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] p-3 text-xs text-[#2B6B4D]">{feedback}</div>}

      {/* Compact 3-Step Incident Reporter */}
      {showReport && (
        <form onSubmit={handleSubmitIncident} className="frost-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-ink">New Incident Report</h2>
            <div className="flex gap-1.5 text-[11px] font-semibold">
              {[1, 2, 3].map((s) => (
                <span
                  key={s}
                  className={`rounded-full px-2.5 py-0.5 ${
                    step === s ? "bg-frost-500 text-white" : step > s ? "bg-[#E8F5EE] text-[#2B6B4D]" : "bg-mist-100 text-ink-muted"
                  }`}
                >
                  Step {s}
                </span>
              ))}
            </div>
          </div>

          {step === 1 && (
            <div className="space-y-3">
              <div className="text-xs font-medium text-ink-secondary">1. What happened?</div>
              <div className="flex flex-wrap gap-2">
                {INCIDENT_TYPES.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => {
                      setForm({ ...form, incident_type: t.id });
                      setStep(2);
                    }}
                    className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                      form.incident_type === t.id
                        ? "border-frost-500 bg-pastel-ice text-frost-600"
                        : "border-mist-200 bg-mist-50 text-ink-secondary hover:bg-pastel-ice"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-3">
              <div className="text-xs font-medium text-ink-secondary">2. How urgent &amp; short headline</div>
              <div className="flex gap-2">
                {["moderate", "high", "critical"].map((sev) => (
                  <button
                    key={sev}
                    type="button"
                    onClick={() => setForm({ ...form, severity: sev })}
                    className={`rounded-xl border px-3.5 py-1.5 text-xs font-semibold capitalize ${
                      form.severity === sev
                        ? sev === "critical"
                          ? "border-[#F2C0CA] bg-[#FCE8EC] text-[#963042]"
                          : sev === "high"
                          ? "border-[#F5CDB4] bg-[#FDEEE4] text-[#9A4D21]"
                          : "border-[#F4DEAB] bg-[#FEF6E4] text-[#8A5E14]"
                        : "border-mist-200 bg-mist-50 text-ink-secondary"
                    }`}
                  >
                    {sev}
                  </button>
                ))}
              </div>
              <input
                required
                placeholder="Short title (e.g. Ice patch on North Ramp)"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                className="frost-input w-full px-3.5 py-2 text-sm"
              />
              <div className="flex justify-between">
                <button type="button" onClick={() => setStep(1)} className="text-xs text-ink-muted hover:text-ink">
                  ← Back
                </button>
                <button
                  type="button"
                  disabled={form.title.trim().length < 3}
                  onClick={() => setStep(3)}
                  className="rounded-xl bg-frost-500 px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
                >
                  Next →
                </button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-3">
              <div className="text-xs font-medium text-ink-secondary">3. Add quick location or details</div>
              <textarea
                required
                rows={2}
                placeholder="Where is it and what should the team know?"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="frost-input w-full px-3.5 py-2 text-sm"
              />
              <div className="flex justify-between">
                <button type="button" onClick={() => setStep(2)} className="text-xs text-ink-muted hover:text-ink">
                  ← Back
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-[#3D8B68] px-4 py-2 text-xs font-semibold text-white hover:bg-[#317254]"
                >
                  Submit Report
                </button>
              </div>
            </div>
          )}
        </form>
      )}

      <div className="grid lg:grid-cols-2 gap-5">
        {/* Live Worker Requests & Alerts */}
        <div className="frost-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-ink">Live Requests &amp; Alerts</h2>
            {alerts.some((a) => a.is_acknowledged) && (
              <button
                type="button"
                onClick={() => api.clearOldMessages().then(loadData)}
                className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-muted hover:text-ink"
              >
                <Trash2 className="h-3 w-3" /> Clear acknowledged
              </button>
            )}
          </div>

          {alerts.length === 0 ? (
            <p className="text-xs text-ink-muted py-4 text-center">No active alerts or help requests.</p>
          ) : (
            alerts.map((a) => (
              <div key={a.id} className="frost-surface rounded-xl p-3.5 space-y-2 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-ink">{a.title}</div>
                    <div className="text-[10px] text-ink-muted">{formatTimestamp(a.created_at)}</div>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${
                      a.is_acknowledged
                        ? "bg-mist-100 text-ink-muted"
                        : a.severity === "critical"
                        ? "bg-[#FCE8EC] text-[#963042]"
                        : "bg-[#FEF6E4] text-[#8A5E14]"
                    }`}
                  >
                    {a.is_acknowledged ? "Done" : a.severity}
                  </span>
                </div>
                <p className="text-ink-secondary">{a.message}</p>
                {a.manager_response && (
                  <div className="rounded-lg bg-white border border-mist-200 px-2.5 py-1.5 text-[11px] text-[#2B6B4D]">
                    Your reply: {a.manager_response}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <input
                    value={replyDrafts[a.id] || ""}
                    onChange={(e) => setReplyDrafts({ ...replyDrafts, [a.id]: e.target.value })}
                    placeholder="Reply to worker..."
                    className="frost-input flex-1 min-w-[140px] px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => handleReplyAlert(a.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-frost-500 px-2.5 py-1.5 text-[11px] font-semibold text-white hover:bg-frost-600"
                  >
                    <Send className="h-3 w-3" /> Send
                  </button>
                  {!a.is_acknowledged && (
                    <button
                      type="button"
                      onClick={() => api.acknowledgeAlert(a.id).then(loadData)}
                      className="inline-flex items-center gap-1 rounded-lg bg-[#E8F5EE] border border-[#BFE2CF] px-2.5 py-1.5 text-[11px] font-semibold text-[#2B6B4D]"
                    >
                      <Check className="h-3 w-3" /> Ack
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Incident Log */}
        <div className="frost-card rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-bold text-ink">Incident Tracker</h2>
          {incidents.length === 0 ? (
            <p className="text-xs text-ink-muted py-4 text-center">No incidents logged.</p>
          ) : (
            incidents.map((inc) => (
              <div key={inc.id} className="frost-surface rounded-xl p-3.5 space-y-2 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-ink">{inc.title}</div>
                    <div className="text-[10px] text-ink-muted capitalize">
                      {inc.incident_type.replace("_", " ")} · {formatTimestamp(inc.created_at)}
                    </div>
                  </div>
                  <select
                    value={inc.status}
                    onChange={(e) => handleUpdateIncident(inc.id, e.target.value)}
                    className="frost-input px-2 py-1 text-[11px] font-medium"
                  >
                    <option value="open">Open</option>
                    <option value="investigating">In Progress</option>
                    <option value="resolved">Resolved</option>
                  </select>
                </div>
                <p className="text-ink-secondary">{inc.description}</p>
                {inc.manager_response && (
                  <div className="rounded-lg bg-white border border-mist-200 px-2.5 py-1.5 text-[11px] text-[#2B6B4D]">
                    Note sent: {inc.manager_response}
                  </div>
                )}
                <div className="flex gap-2">
                  <input
                    value={incNotes[inc.id] || ""}
                    onChange={(e) => setIncNotes({ ...incNotes, [inc.id]: e.target.value })}
                    placeholder="Optional update note to worker..."
                    className="frost-input flex-1 px-2.5 py-1 text-[11px]"
                  />
                  <button
                    type="button"
                    onClick={() => handleUpdateIncident(inc.id, inc.status)}
                    className="rounded-lg border border-mist-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-frost-600 hover:bg-pastel-ice"
                  >
                    Send Note
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
