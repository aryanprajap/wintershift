import React, { useState } from "react";
import { Mic, MicOff, Send, Volume2, VolumeX, Sparkles, AlertTriangle } from "lucide-react";
import { useVoiceCopilot } from "../hooks/useVoiceCopilot";
import { extractErrorMessage } from "../utils/formatters";

export function VoiceCopilotPanel({ role = "manager", siteId = null, onSubmitQuery }) {
  const [language, setLanguage] = useState("en");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);

  const {
    transcript,
    setTranscript,
    listening,
    speaking,
    micStatus,
    speechSupported,
    synthesisSupported,
    voiceError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  } = useVoiceCopilot(language);

  const suggestions =
    role === "manager"
      ? [
          "Who are the highest risk workers right now?",
          "Why did the schedule change?",
          "Which tasks are restricted by Protection Mode?",
          "Mausam aur site risk summary batao",
          "आज साइट पर जोखिम और मौसम की स्थिति क्या है?",
        ]
      : [
          "What are my assigned tasks today?",
          "Aaj mera risk aur safety precautions kya hain?",
          "मेरे आज के कार्य और सुरक्षा नियम बताएं",
          "When is my next warming break?",
          "Mera PPE missing hai kya karun?",
        ];

  const handleSend = async (customText = null) => {
    const query = (customText ?? transcript).trim();
    if (!query) return;
    setError("");
    setLoading(true);
    try {
      const res = await onSubmitQuery({ text: query, language, site_id: siteId });
      setHistory((prev) => [{ query, response: res }, ...prev]);
      if (!customText) setTranscript("");
      if (synthesisSupported && res.speech_text) {
        speak(res.speech_text);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="frost-card rounded-2xl p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-bold text-white">
              <Sparkles className="h-5 w-5 text-sky-400" />
              {role === "manager" ? "Manager Operations Voice Copilot" : "Worker Safety Voice Copilot"}
            </h2>
            <p className="text-xs text-slate-400">
              Grounded in live WinterShift database records. Supports English, Hindi, and Hinglish with editable transcripts.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-xs text-slate-400">Language:</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-lg border border-slate-700 bg-arctic-900 px-3 py-1.5 text-xs font-medium text-slate-100 focus:border-sky-400 focus:outline-none"
            >
              <option value="en">English</option>
              <option value="hinglish">Hinglish</option>
              <option value="hi">Hindi (हिन्दी)</option>
            </select>
            {synthesisSupported && (
              <button
                type="button"
                onClick={() => (speaking ? stopSpeaking() : history[0] && speak(history[0].response.speech_text))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-arctic-900 px-2.5 py-1.5 text-xs text-slate-300 hover:border-sky-500"
                title={speaking ? "Stop Speech" : "Replay Latest Response"}
              >
                {speaking ? <VolumeX className="h-4 w-4 text-rose-400" /> : <Volume2 className="h-4 w-4 text-sky-400" />}
                {speaking ? "Stop" : "Speak"}
              </button>
            )}
          </div>
        </div>

        {(voiceError || !speechSupported) && (
          <div className="mb-3 flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 text-xs text-amber-200">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <span>
              {voiceError ||
                "Browser microphone speech recognition unavailable here. Text input and editable transcript fallback remain fully functional."}
            </span>
          </div>
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            onClick={listening ? stopListening : startListening}
            className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold transition ${
              listening
                ? "bg-rose-600 text-white animate-pulse"
                : "border border-sky-500/40 bg-sky-500/15 text-sky-300 hover:bg-sky-500/25"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            {listening ? "Stop Mic" : "Speak"}
          </button>

          <textarea
            rows={2}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder={
              language === "hi"
                ? "अपना प्रश्न यहाँ बोलें या टाइप/संपादित करें..."
                : language === "hinglish"
                ? "Apna sawaal bolein ya yahan type/edit karein..."
                : "Speak or type/edit your question before sending..."
            }
            className="flex-1 rounded-xl border border-slate-700 bg-arctic-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-400 focus:outline-none"
          />

          <button
            type="button"
            disabled={loading || !transcript.trim()}
            onClick={() => handleSend()}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-sky-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {loading ? "Thinking..." : "Ask"}
          </button>
        </div>

        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
          <span>Mic Status: {micStatus.toUpperCase()} (Transcript is always editable)</span>
          <span>Intent-grounded &amp; role-isolated</span>
        </div>

        {error && (
          <div className="mt-3 rounded-lg border border-red-500/40 bg-red-500/15 p-2.5 text-xs text-red-200">{error}</div>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          {suggestions.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => {
                setTranscript(prompt);
                handleSend(prompt);
              }}
              className="rounded-full border border-slate-700 bg-arctic-900 px-3 py-1 text-xs text-slate-300 hover:border-sky-400 hover:text-sky-300"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-3">
        {history.length === 0 ? (
          <div className="frost-card rounded-xl p-6 text-center text-sm text-slate-400">
            Ask a voice or text question above to inspect grounded WinterShift operational intelligence.
          </div>
        ) : (
          history.map((item, idx) => (
            <div key={idx} className="frost-card rounded-xl p-4 space-y-2">
              <div className="flex items-center justify-between gap-2 text-xs text-slate-400">
                <span className="font-semibold text-sky-300">You ({item.response.language})</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px]">
                  Intent: {item.response.detected_intent}
                </span>
              </div>
              <p className="text-sm text-slate-200">{item.query}</p>
              <div className="rounded-lg border border-sky-500/20 bg-arctic-950/90 p-3">
                <div className="mb-1 flex items-center justify-between">
                  <span className="text-xs font-semibold text-emerald-300">WinterShift Grounded Reply</span>
                  {synthesisSupported && (
                    <button
                      type="button"
                      onClick={() => speak(item.response.speech_text)}
                      className="inline-flex items-center gap-1 text-xs text-sky-400 hover:underline"
                    >
                      <Volume2 className="h-3.5 w-3.5" /> Read Aloud
                    </button>
                  )}
                </div>
                <p className="text-sm leading-relaxed text-white">{item.response.response_text}</p>
                <p className="mt-2 text-[11px] text-slate-400">{item.response.disclaimer}</p>
              </div>
              <details className="text-xs text-slate-400">
                <summary className="cursor-pointer hover:text-slate-200">View grounded database facts</summary>
                <pre className="mt-2 overflow-x-auto rounded bg-slate-950 p-2 font-mono text-[11px] text-sky-200">
                  {JSON.stringify(item.response.grounded_facts, null, 2)}
                </pre>
              </details>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
