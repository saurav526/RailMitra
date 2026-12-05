import { useState } from "react";
import { Mic, MicOff } from "lucide-react";
import { useAppStore } from "../store/useAppStore.js";

const SPEECH_LOCALE = {
  en: "en-IN",
  hi: "hi-IN",
  "hi-Latn": "en-IN",
  mr: "mr-IN",
  "mr-Latn": "mr-IN",
};

/** @param {{onTranscript: (text: string) => void}} props */
export default function VoiceInput({ onTranscript }) {
  const language = useAppStore((s) => s.language);
  const [listening, setListening] = useState(false);

  const SpeechRec =
    typeof window !== "undefined"
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;

  if (!SpeechRec) return null;

  const handleToggle = () => {
    if (listening) return;
    const rec = new SpeechRec();
    rec.lang = SPEECH_LOCALE[language] || "en-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    setListening(true);

    rec.onresult = (event) => {
      const text = event.results?.[0]?.[0]?.transcript || "";
      if (text.trim()) onTranscript(text.trim());
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-label={listening ? "Listening" : "Voice input"}
      className={`p-2.5 rounded-full border transition ${
        listening
          ? "bg-red-50 border-red-300 text-red-600 animate-pulse"
          : "bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100"
      }`}
    >
      {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
    </button>
  );
}
