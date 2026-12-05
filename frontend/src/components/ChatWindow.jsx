import { useEffect, useRef, useState } from "react";
import { Send, WifiOff } from "lucide-react";
import MessageBubble from "./MessageBubble.jsx";
import QuickReplies from "./QuickReplies.jsx";
import VoiceInput from "./VoiceInput.jsx";
import { useChat } from "../hooks/useChat.js";
import { useStrings } from "../i18n/index.js";

export default function ChatWindow() {
  const { messages, sendMessage, isSending, suggestions } = useChat();
  const t = useStrings();
  const [input, setInput] = useState("");
  const [isOnline, setIsOnline] = useState(
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const endRef = useRef(null);

  useEffect(() => {
    const onUp = () => setIsOnline(true);
    const onDown = () => setIsOnline(false);
    window.addEventListener("online", onUp);
    window.addEventListener("offline", onDown);
    return () => {
      window.removeEventListener("online", onUp);
      window.removeEventListener("offline", onDown);
    };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, isSending]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim()) return;
    sendMessage(input);
    setInput("");
  };

  const lastBotWithChips = [...messages]
    .reverse()
    .find((m) => m.sender === "bot" && m.quickReplies?.length > 0);
  const activeChips = lastBotWithChips ? lastBotWithChips.quickReplies : suggestions;

  return (
    <div className="flex flex-col h-[calc(100dvh-7.5rem)] max-w-2xl mx-auto">
      {!isOnline && (
        <div className="flex items-center gap-2 bg-amber-100 text-amber-900 text-xs px-3 py-2 rounded-lg mb-2">
          <WifiOff className="w-4 h-4 shrink-0" />
          <span>{t.offlineBanner}</span>
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-3 px-1 py-2">
        {messages.length === 0 && (
          <div className="bg-white border border-slate-200 rounded-xl p-4 text-sm text-slate-600 shadow-sm">
            <p className="font-medium text-slate-800 mb-1">{t.appTitle} — {t.subtitle}</p>
            <p className="text-xs">
              Ask in English, Hindi, Hinglish, or Marathi. Tap a suggestion below to start.
            </p>
          </div>
        )}

        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}

        {isSending && (
          <div className="flex items-start">
            <div className="bg-white border border-slate-200 rounded-2xl px-4 py-2 text-xs text-slate-500 animate-pulse">
              Checking live train data...
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="pt-2 space-y-2 border-t border-slate-200 bg-slate-50">
        <QuickReplies items={activeChips} onSelect={sendMessage} />

        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <VoiceInput onTranscript={(txt) => sendMessage(txt)} />
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t.inputPlaceholder}
            maxLength={500}
            className="flex-1 bg-white border border-slate-300 rounded-full px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
          <button
            type="submit"
            disabled={isSending || !input.trim()}
            aria-label={t.send}
            className="p-2.5 rounded-full bg-blue-800 text-white hover:bg-blue-900 disabled:opacity-40 transition"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
