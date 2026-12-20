import React, { useRef, useState } from "react";
import { Mic, MicOff, Send, Volume2, VolumeX, Sparkles, AlertCircle, CheckCircle2, XCircle, Zap } from "lucide-react";
import { useVoiceCopilot } from "../hooks/useVoiceCopilot";
import { api } from "../services/api";
import { extractErrorMessage } from "../utils/formatters";

export function VoiceCopilotPanel({ role = "manager", siteId = null, onSubmitQuery, onActionCompleted }) {
  const [language, setLanguage] = useState("en");
  const [loading, setLoading] = useState(false);
  const [actionBusyId, setActionBusyId] = useState("");
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [dynamicPrompts, setDynamicPrompts] = useState(null);
  const lastSpokenIdRef = useRef(0);

  const {
    transcript,
    setTranscript,
    listening,
    speaking,
    speechSupported,
    synthesisSupported,
    voiceError,
    availableVoices,
    selectedVoiceURI,
    setSelectedVoiceURI,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  } = useVoiceCopilot(language);

  const indianVoices = availableVoices.filter(
    (v) => v.lang?.toLowerCase().startsWith("hi") || v.lang?.toLowerCase() === "en-in"
  );
  const voiceOptions = indianVoices.length > 0 ? indianVoices : availableVoices.slice(0, 12);

  const defaultSuggestions =
    role === "manager"
      ? [
          "Who should I check on first today?",
          "Add worker Priya Sharma, skill crane rigging, high cold tolerance",
          "Message all workers: watch for black ice near the ramp",
          "Aaj ka mausam aur precautions samjhao",
        ]
      : [
          "What are my tasks today?",
          "How much cold time do I have left?",
          "Tell my manager my gloves are wet and I need help",
          "Log a 15-minute warm break",
        ];

  const chips = dynamicPrompts && dynamicPrompts.length > 0 ? dynamicPrompts : defaultSuggestions;

  const speakOnce = (msgId, speechText) => {
    if (!synthesisSupported || !speechText || lastSpokenIdRef.current === msgId) return;
    lastSpokenIdRef.current = msgId;
    speak(speechText);
  };

  const handleSend = async (customText = null) => {
    const query = (customText ?? transcript).trim();
    if (!query || loading) return;
    setError("");
    setLoading(true);
    try {
      const latestPending = history.find((h) => h.actionStatus === "pending" && h.response.pending_action?.id);
      const res = await onSubmitQuery({
        text: query,
        language,
        site_id: siteId,
        pending_action_id: latestPending?.response?.pending_action?.id || undefined,
      });
      const msgId = Date.now();
      const newEntry = {
        id: msgId,
        query,
        response: res,
        actionStatus: res.executed_action ? "executed" : res.pending_action ? "pending" : null,
        actionResult: res.executed_action || null,
      };
      setHistory((prev) => {
        const updated = prev.map((item) => {
          if (res.executed_action && item.response.pending_action?.id === res.executed_action.id) {
            return { ...item, actionStatus: "executed", actionResult: res.executed_action };
          }
          if (res.detected_intent === "action_cancelled" && item.actionStatus === "pending") {
            return { ...item, actionStatus: "cancelled" };
          }
          return item;
        });
        return [newEntry, ...updated];
      });
      if (Array.isArray(res.follow_up_questions) && res.follow_up_questions.length > 0) {
        setDynamicPrompts(res.follow_up_questions);
      }
      if (res.executed_action && onActionCompleted) {
        onActionCompleted(res.executed_action);
      }
      if (!customText) setTranscript("");
      speakOnce(msgId, res.speech_text);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmAction = async (entryId, actionId) => {
    setActionBusyId(actionId);
    setError("");
    try {
      const res = await api.confirmVoiceAction(actionId);
      setHistory((prev) =>
        prev.map((item) =>
          item.id === entryId ? { ...item, actionStatus: "executed", actionResult: res } : item
        )
      );
      if (onActionCompleted) onActionCompleted(res);
      speak(res.message || "Done.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setActionBusyId("");
    }
  };

  const handleCancelAction = async (entryId, actionId) => {
    setActionBusyId(actionId);
    setError("");
    try {
      await api.cancelVoiceAction(actionId);
      setHistory((prev) =>
        prev.map((item) => (item.id === entryId ? { ...item, actionStatus: "cancelled" } : item))
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setActionBusyId("");
    }
  };

  return (
    <div className="space-y-4">
      <div className="frost-card rounded-2xl p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-lg font-bold text-ink">
              <Sparkles className="h-5 w-5 text-frost-500" />
              {role === "manager" ? "FrostIQ Assistant" : "Safety Assistant"}
            </h1>
            <p className="text-xs text-ink-muted">
              {role === "manager"
                ? "Ask about any worker or schedule, add crew, or send messages."
                : "Ask about your shift, call for help, or log a break."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="frost-input px-3 py-1.5 text-xs font-medium"
              aria-label="Language"
            >
              <option value="en">English</option>
              <option value="hinglish">Hinglish</option>
              <option value="hi">Hindi (हिन्दी)</option>
            </select>

            {synthesisSupported && voiceOptions.length > 0 && (
              <select
                value={selectedVoiceURI}
                onChange={(e) => setSelectedVoiceURI(e.target.value)}
                className="frost-input max-w-[170px] px-2.5 py-1.5 text-xs"
                aria-label="Voice"
                title="Choose speaking voice"
              >
                {voiceOptions.map((v) => (
                  <option key={v.voiceURI} value={v.voiceURI}>
                    {v.name.replace(/^Microsoft |^Google /, "")} ({v.lang})
                  </option>
                ))}
              </select>
            )}

            {synthesisSupported && (
              <button
                type="button"
                onClick={() => (speaking ? stopSpeaking() : history[0] && speak(history[0].response.speech_text))}
                className="inline-flex items-center gap-1 rounded-xl border border-mist-200 bg-mist-50 px-3 py-1.5 text-xs font-medium text-ink-secondary hover:bg-pastel-ice"
              >
                {speaking ? <VolumeX className="h-3.5 w-3.5 text-[#C24B5F]" /> : <Volume2 className="h-3.5 w-3.5 text-frost-500" />}
                {speaking ? "Stop" : "Replay"}
              </button>
            )}
          </div>
        </div>

        {(voiceError || !speechSupported) && (
          <div className="mb-3 flex items-center gap-2 rounded-xl border border-[#F4DEAB] bg-[#FEF6E4] px-3 py-2 text-xs text-[#8A5E14]">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{voiceError || "Voice input isn't available here — type your command below."}</span>
          </div>
        )}

        <div className="flex flex-col gap-2.5 sm:flex-row">
          <button
            type="button"
            onClick={listening ? stopListening : startListening}
            className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
              listening
                ? "bg-[#C24B5F] text-white animate-pulse"
                : "bg-pastel-ice text-frost-600 border border-frost-200 hover:bg-frost-100"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            {listening ? "Listening..." : "Speak"}
          </button>

          <textarea
            rows={2}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder={
              language === "hi"
                ? "अपना सवाल या निर्देश बोलें..."
                : language === "hinglish"
                ? "Apna sawaal ya command bolein..."
                : role === "manager"
                ? "Ask a question or give a command (e.g. Message Rohan to take a break)..."
                : "Ask about your shift, call help, or log a break..."
            }
            className="frost-input flex-1 px-3.5 py-2 text-sm resize-none"
          />

          <button
            type="button"
            disabled={loading || !transcript.trim()}
            onClick={() => handleSend()}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-frost-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-frost-600 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {loading ? "..." : "Ask"}
          </button>
        </div>

        {error && (
          <div className="mt-3 rounded-xl border border-[#F2C0CA] bg-[#FCE8EC] p-2.5 text-xs text-[#862B3D]">{error}</div>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          {chips.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => {
                setTranscript(prompt);
                handleSend(prompt);
              }}
              className="rounded-full border border-mist-200 bg-mist-50 px-3 py-1.5 text-xs text-ink-secondary hover:border-frost-400 hover:bg-pastel-ice hover:text-ink transition"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation Thread */}
      <div className="space-y-3">
        {history.length === 0 ? (
          <div className="frost-card rounded-2xl p-8 text-center text-sm text-ink-muted">
            {role === "manager"
              ? "Try asking about a worker, checking visibility, adding a crew member, or sending a message."
              : "Tap a suggestion or ask about your tasks, cold time, gear, or safety precautions."}
          </div>
        ) : (
          history.map((item) => {
            const pa = item.response.pending_action;
            return (
              <div key={item.id} className="frost-card rounded-2xl p-5 space-y-3">
                <div className="flex justify-end">
                  <div className="max-w-xl rounded-2xl rounded-br-md bg-frost-500 px-4 py-2.5 text-sm text-white">
                    {item.query}
                  </div>
                </div>

                <div className="flex justify-start">
                  <div className="w-full max-w-2xl rounded-2xl rounded-bl-md bg-pastel-ice border border-frost-100 px-4 py-3.5 space-y-3">
                    <div className="flex items-center justify-between gap-4">
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-frost-600">
                        FrostIQ
                        {item.response.engine_used && item.response.engine_used !== "smart_local" && (
                          <span className="rounded-full bg-pastel-lavender px-2 py-0.5 text-[10px] text-[#53468F]">
                            {item.response.engine_used}
                          </span>
                        )}
                      </span>
                      {synthesisSupported && (
                        <button
                          type="button"
                          onClick={() => speak(item.response.speech_text)}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-frost-500 hover:underline"
                        >
                          <Volume2 className="h-3.5 w-3.5" /> Read aloud
                        </button>
                      )}
                    </div>
                    <p className="text-sm leading-relaxed text-ink">{item.response.response_text}</p>

                    {/* Action Preview / Confirmation Card */}
                    {pa && item.actionStatus === "pending" && (
                      <div className="rounded-xl border border-frost-200 bg-white p-3.5 space-y-2.5">
                        <div className="flex items-center gap-2 text-xs font-semibold text-ink">
                          <Zap className="h-4 w-4 text-frost-500 shrink-0" />
                          <span>{pa.summary}</span>
                        </div>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            disabled={actionBusyId === pa.id}
                            onClick={() => handleConfirmAction(item.id, pa.id)}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-[#3D8B68] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#317254] disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {actionBusyId === pa.id ? "Working..." : "Confirm"}
                          </button>
                          <button
                            type="button"
                            disabled={actionBusyId === pa.id}
                            onClick={() => handleCancelAction(item.id, pa.id)}
                            className="inline-flex items-center gap-1 rounded-xl border border-mist-200 bg-mist-50 px-3 py-1.5 text-xs font-medium text-ink-secondary hover:bg-[#FCE8EC] hover:text-[#963042]"
                          >
                            <XCircle className="h-3.5 w-3.5" /> Cancel
                          </button>
                        </div>
                      </div>
                    )}

                    {item.actionStatus === "executed" && item.actionResult && (
                      <div className="inline-flex items-center gap-2 rounded-xl border border-[#BFE2CF] bg-[#E8F5EE] px-3 py-2 text-xs font-semibold text-[#2B6B4D]">
                        <CheckCircle2 className="h-4 w-4 shrink-0" />
                        <span>Done: {item.actionResult.message || item.actionResult.summary}</span>
                      </div>
                    )}

                    {item.actionStatus === "cancelled" && (
                      <div className="inline-flex items-center gap-1.5 rounded-xl bg-mist-100 px-3 py-1.5 text-xs text-ink-muted">
                        <XCircle className="h-3.5 w-3.5" /> Cancelled
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
