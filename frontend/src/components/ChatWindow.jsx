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
    <div className="flex flex-col h-[calc(100dvh-7.5rem)] max-w-4xl mx-auto">
      {!isOnline && (
        <div className="flex items-center gap-2 bg-amber-100/95 backdrop-blur-sm text-amber-900 text-xs px-3 py-2 rounded-xl border border-amber-200 mb-2 shadow-sm">
          <WifiOff className="w-4 h-4 shrink-0" />
          <span>{t.offlineBanner}</span>
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-3 px-1 py-2">
        {messages.length === 0 && (
          <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-5 text-sm text-slate-600 shadow-md shadow-slate-900/5 space-y-4">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <p className="font-bold text-lg text-slate-900 tracking-tight">
                  {t.appTitle} — {t.subtitle}
                </p>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Ask about live running status, delays, expected platforms, or trains between
                  stations. Grounded strictly in RailMitra&apos;s verified schedule &amp; live feed.
                </p>
              </div>
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-blue-50 border border-blue-200 text-[10px] font-semibold text-blue-800">
                EN • हिंदी • मराठी • Hinglish
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {[
                { label: "Live Running Status", query: "Where is 12951 now?" },
                { label: "Hinglish Delay Check", query: "Mumbai Rajdhani kitni late hai?" },
                { label: "Platform Enquiry", query: "Which platform will 12627 come at Pune?" },
                { label: "Trains Between Stations", query: "Trains from Pune to Delhi tomorrow" },
              ].map((item) => (
                <button
                  key={item.query}
                  type="button"
                  onClick={() => sendMessage(item.query)}
                  className="text-left p-3 rounded-xl border border-slate-200/90 bg-slate-50/70 hover:bg-blue-50/80 hover:border-blue-300 transition group"
                >
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-blue-700">
                    {item.label}
                  </div>
                  <div className="text-xs font-medium text-slate-800 mt-0.5 group-hover:text-blue-950">
                    &ldquo;{item.query}&rdquo;
                  </div>
                </button>
              ))}
            </div>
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

      <div className="pt-2.5 px-2.5 pb-2 space-y-2 border border-slate-200/90 bg-white/90 backdrop-blur-md rounded-2xl shadow-sm">
        <QuickReplies items={activeChips} onSelect={sendMessage} />

        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <VoiceInput onTranscript={(txt) => sendMessage(txt)} />
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t.inputPlaceholder}
            maxLength={500}
            className="flex-1 bg-white border border-slate-300 rounded-full px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-600 shadow-inner"
          />
          <button
            type="submit"
            disabled={isSending || !input.trim()}
            aria-label={t.send}
            className="p-2.5 rounded-full bg-blue-800 text-white hover:bg-blue-900 disabled:opacity-40 transition shadow-sm"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
