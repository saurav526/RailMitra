import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ChatWindow from "./ChatWindow.jsx";
import { useAppStore } from "../store/useAppStore.js";

describe("ChatWindow", () => {
  beforeEach(() => {
    useAppStore.setState({ messages: [], language: "en" });
    globalThis.fetch = vi.fn((url) => {
      if (String(url).includes("/chat/suggestions")) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve([{ label: "Where is 12951?", payload: "Where is 12951 now?" }]),
        });
      }
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            text: "Train 12951 Mumbai Rajdhani is running on time.",
            quick_replies: [],
            card: null,
            language: "en",
          }),
      });
    });
  });

  it("sends a message and renders bot reply", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ChatWindow />
        </MemoryRouter>
      </QueryClientProvider>
    );

    const input = screen.getByPlaceholderText(/Ask about a train/i);
    fireEvent.change(input, { target: { value: "Where is 12951 now?" } });
    fireEvent.submit(input.closest("form"));

    await waitFor(() => {
      expect(screen.getByText(/Train 12951 Mumbai Rajdhani is running on time/i)).toBeInTheDocument();
    });
  });
});
