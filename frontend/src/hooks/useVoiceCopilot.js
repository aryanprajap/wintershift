import { useCallback, useEffect, useRef, useState } from "react";

const SPEECH_LANG_MAP = {
  en: "en-IN",
  hi: "hi-IN",
  hinglish: "en-IN",
};

export function useVoiceCopilot(language = "en") {
  const SpeechRecognition =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const speechSupported = Boolean(SpeechRecognition);
  const synthesisSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  const [transcript, setTranscript] = useState("");
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [micStatus, setMicStatus] = useState(
    speechSupported ? "ready" : "unsupported"
  );
  const [voiceError, setVoiceError] = useState("");
  const recognitionRef = useRef(null);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore cleanup
        }
      }
      if (synthesisSupported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [synthesisSupported]);

  const startListening = useCallback(() => {
    if (!SpeechRecognition) {
      setMicStatus("unsupported");
      setVoiceError("Web Speech recognition is not supported in this browser. Use the editable text input below.");
      return;
    }
    setVoiceError("");
    try {
      const rec = new SpeechRecognition();
      rec.lang = SPEECH_LANG_MAP[language] || "en-IN";
      rec.interimResults = true;
      rec.continuous = false;

      rec.onstart = () => {
        setListening(true);
        setMicStatus("listening");
      };
      rec.onresult = (event) => {
        let text = "";
        for (let i = 0; i < event.results.length; i += 1) {
          text += event.results[i][0].transcript;
        }
        setTranscript(text.trim());
      };
      rec.onerror = (event) => {
        setListening(false);
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          setMicStatus("denied");
          setVoiceError(
            "Microphone permission denied. Switched to text input mode—you can type or edit your query below."
          );
        } else {
          setMicStatus("error");
          setVoiceError(`Speech recognition issue (${event.error}). You can edit and submit text directly.`);
        }
      };
      rec.onend = () => {
        setListening(false);
        setMicStatus((prev) => (prev === "listening" ? "ready" : prev));
      };

      recognitionRef.current = rec;
      rec.start();
    } catch {
      setListening(false);
      setMicStatus("error");
      setVoiceError("Unable to start microphone. Please use the text input box.");
    }
  }, [SpeechRecognition, language]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    setListening(false);
  }, []);

  const speak = useCallback(
    (text) => {
      if (!synthesisSupported || !text) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = SPEECH_LANG_MAP[language] || "en-IN";
        utter.rate = 1.0;
        utter.onstart = () => setSpeaking(true);
        utter.onend = () => setSpeaking(false);
        utter.onerror = () => setSpeaking(false);
        window.speechSynthesis.speak(utter);
      } catch {
        setSpeaking(false);
      }
    },
    [language, synthesisSupported]
  );

  const stopSpeaking = useCallback(() => {
    if (synthesisSupported) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  }, [synthesisSupported]);

  return {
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
  };
}
