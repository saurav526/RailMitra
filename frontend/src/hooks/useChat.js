import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client.js";
import { useAppStore } from "../store/useAppStore.js";

export function useChat() {
  const { sessionId, language, messages, addMessage, setLanguage } = useAppStore();

  const suggestionsQuery = useQuery({
    queryKey: ["suggestions", language],
    queryFn: () => api.getSuggestions(language),
    staleTime: 60_000,
  });

  const sendMutation = useMutation({
    mutationFn: (text) =>
      api.sendChat({
        session_id: sessionId,
        message: text,
        channel: "web",
        language_hint: language,
      }),
    onMutate: (text) => {
      addMessage({
        id: `u-${Date.now()}`,
        sender: "user",
        text,
        timestamp: new Date().toISOString(),
      });
    },
    onSuccess: (reply) => {
      if (reply.language && reply.language !== language) {
        setLanguage(reply.language);
      }
      addMessage({
        id: `b-${Date.now()}`,
        sender: "bot",
        text: reply.text,
        quickReplies: reply.quick_replies || [],
        card: reply.card || null,
        timestamp: new Date().toISOString(),
      });
    },
    onError: (err) => {
      addMessage({
        id: `e-${Date.now()}`,
        sender: "bot",
        text: err.message || "Network error. Please check your connection and try again.",
        isError: true,
        timestamp: new Date().toISOString(),
      });
    },
  });

  return {
    messages,
    sendMessage: (text) => {
      const trimmed = text.trim();
      if (!trimmed || sendMutation.isPending) return;
      sendMutation.mutate(trimmed);
    },
    isSending: sendMutation.isPending,
    suggestions: suggestionsQuery.data || [],
  };
}
