import { api } from "../api/client.js";
import { useAppStore } from "../store/useAppStore.js";

const LANG_OPTIONS = [
  { code: "en", label: "EN" },
  { code: "hi", label: "हिं" },
  { code: "mr", label: "म" },
  { code: "hi-Latn", label: "Hinglish" },
];

export default function LanguageSwitcher() {
  const { sessionId, language, setLanguage } = useAppStore();

  const handleSelect = async (code) => {
    setLanguage(code);
    try {
      await api.setSessionLanguage(sessionId, code);
    } catch {
      // Keep local preference even if offline
    }
  };

  return (
    <div className="flex items-center gap-1 bg-blue-800/60 p-0.5 rounded-lg" role="group" aria-label="Language selector">
      {LANG_OPTIONS.map((opt) => {
        const active = language === opt.code;
        return (
          <button
            key={opt.code}
            type="button"
            onClick={() => handleSelect(opt.code)}
            className={`px-2 py-1 text-xs font-medium rounded-md transition ${
              active
                ? "bg-white text-blue-900 shadow-sm"
                : "text-blue-100 hover:bg-blue-700/60"
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
