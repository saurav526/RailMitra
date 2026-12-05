import { create } from "zustand";

function generateUuid() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}

function getInitialSessionId() {
  try {
    const saved = localStorage.getItem("railmitra_session_id");
    if (saved) return saved;
    const id = generateUuid();
    localStorage.setItem("railmitra_session_id", id);
    return id;
  } catch {
    return generateUuid();
  }
}

export const useAppStore = create((set) => ({
  sessionId: getInitialSessionId(),
  language: "en",
  messages: [],
  setLanguage: (language) => set({ language }),
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  clearMessages: () => set({ messages: [] }),
}));
