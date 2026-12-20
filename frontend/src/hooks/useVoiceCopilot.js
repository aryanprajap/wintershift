import { useCallback, useEffect, useRef, useState } from "react";

const RECOGNITION_LANG_MAP = {
  en: "en-IN",
  hi: "hi-IN",
  hinglish: "hi-IN",
};

const PREFERRED_HINDI_VOICE_NAMES = [
  "google हिन्दी",
  "google hindi",
  "swara",
  "madhur",
  "lekha",
  "kalpana",
  "hemant",
  "hindi",
];

const PREFERRED_EN_IN_VOICE_NAMES = [
  "neerja",
  "prabhat",
  "heera",
  "ravi",
  "rishi",
  "veena",
  "google english (india)",
  "india",
];

function pickBestVoice(voices, language) {
  if (!voices || voices.length === 0) return null;
  const lower = (s) => String(s || "").toLowerCase();

  if (language === "hi" || language === "hinglish") {
    const hiVoices = voices.filter((v) => lower(v.lang).startsWith("hi"));
    for (const hint of PREFERRED_HINDI_VOICE_NAMES) {
      const hit = hiVoices.find((v) => lower(v.name).includes(hint));
      if (hit) return hit;
    }
    if (hiVoices.length > 0) return hiVoices[0];

    const enInVoices = voices.filter((v) => lower(v.lang) === "en-in");
    for (const hint of PREFERRED_EN_IN_VOICE_NAMES) {
      const hit = enInVoices.find((v) => lower(v.name).includes(hint));
      if (hit) return hit;
    }
    if (enInVoices.length > 0) return enInVoices[0];
  } else {
    const enIn = voices.filter((v) => lower(v.lang) === "en-in");
    for (const hint of PREFERRED_EN_IN_VOICE_NAMES) {
      const hit = enIn.find((v) => lower(v.name).includes(hint));
      if (hit) return hit;
    }
    if (enIn.length > 0) return enIn[0];
    const en = voices.find((v) => lower(v.lang).startsWith("en"));
    if (en) return en;
  }

  return voices[0];
}

export function useVoiceCopilot(language = "en") {
  const SpeechRecognition =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const speechSupported = Boolean(SpeechRecognition);
  const synthesisSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  const [transcript, setTranscript] = useState("");
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [micStatus, setMicStatus] = useState(speechSupported ? "ready" : "unsupported");
  const [voiceError, setVoiceError] = useState("");
  const [availableVoices, setAvailableVoices] = useState([]);
  const [selectedVoiceURI, setSelectedVoiceURI] = useState("");
  const recognitionRef = useRef(null);
  const speakTokenRef = useRef(0);

  useEffect(() => {
    if (!synthesisSupported) return;
    const loadVoices = () => {
      const list = window.speechSynthesis.getVoices() || [];
      setAvailableVoices(list);
    };
    loadVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.("voiceschanged", loadVoices);
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
      speakTokenRef.current += 1;
      window.speechSynthesis.cancel();
    };
  }, [synthesisSupported]);

  useEffect(() => {
    const best = pickBestVoice(availableVoices, language);
    if (best) {
      setSelectedVoiceURI(best.voiceURI);
    }
  }, [availableVoices, language]);

  const startListening = useCallback(() => {
    if (!SpeechRecognition) {
      setMicStatus("unsupported");
      setVoiceError("Voice input isn't supported in this browser. Type your message below.");
      return;
    }
    if (synthesisSupported) {
      speakTokenRef.current += 1;
      window.speechSynthesis.cancel();
      setSpeaking(false);
    }
    setVoiceError("");
    try {
      const rec = new SpeechRecognition();
      rec.lang = RECOGNITION_LANG_MAP[language] || "en-IN";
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
          setVoiceError("Microphone access is blocked. You can type your question below.");
        } else {
          setMicStatus("error");
          setVoiceError("Could not hear clearly. Try again or type below.");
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
      setVoiceError("Could not start microphone. Type your question below.");
    }
  }, [SpeechRecognition, language, synthesisSupported]);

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
        const myToken = speakTokenRef.current + 1;
        speakTokenRef.current = myToken;
        window.speechSynthesis.cancel();

        const utter = new SpeechSynthesisUtterance(text);
        const voices = availableVoices.length ? availableVoices : window.speechSynthesis.getVoices() || [];
        const chosen =
          voices.find((v) => v.voiceURI === selectedVoiceURI) || pickBestVoice(voices, language);
        if (chosen) {
          utter.voice = chosen;
          utter.lang = chosen.lang || (language === "en" ? "en-IN" : "hi-IN");
        } else {
          utter.lang = language === "en" ? "en-IN" : "hi-IN";
        }
        utter.rate = language === "en" ? 0.98 : 0.94;
        utter.pitch = 1.0;
        utter.onstart = () => {
          if (speakTokenRef.current === myToken) setSpeaking(true);
        };
        utter.onend = () => {
          if (speakTokenRef.current === myToken) setSpeaking(false);
        };
        utter.onerror = () => {
          if (speakTokenRef.current === myToken) setSpeaking(false);
        };
        window.speechSynthesis.speak(utter);
      } catch {
        setSpeaking(false);
      }
    },
    [availableVoices, language, selectedVoiceURI, synthesisSupported]
  );

  const stopSpeaking = useCallback(() => {
    if (synthesisSupported) {
      speakTokenRef.current += 1;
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
    availableVoices,
    selectedVoiceURI,
    setSelectedVoiceURI,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
