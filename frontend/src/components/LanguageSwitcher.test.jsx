import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LanguageSwitcher from "./LanguageSwitcher.jsx";
import { useAppStore } from "../store/useAppStore.js";

describe("LanguageSwitcher", () => {
  beforeEach(() => {
    useAppStore.setState({ language: "en" });
    globalThis.fetch = vi.fn(() =>
      Promise.resolve({ ok: true, json: () => Promise.resolve({ preferred_language: "hi" }) })
    );
  });

  it("updates language in store when Hindi button is clicked", () => {
    render(<LanguageSwitcher />);
    fireEvent.click(screen.getByText("हिं"));
    expect(useAppStore.getState().language).toBe("hi");
  });
});
