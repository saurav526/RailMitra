import en from "./en.json";
import hi from "./hi.json";
import mr from "./mr.json";
import { useAppStore } from "../store/useAppStore.js";

const PACKS = {
  en,
  hi,
  mr,
  "hi-Latn": en,
  "mr-Latn": en,
};

export function useStrings() {
  const language = useAppStore((s) => s.language);
  return PACKS[language] || en;
}
