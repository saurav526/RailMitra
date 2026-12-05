import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import TrainStatusCard from "./TrainStatusCard.jsx";

describe("TrainStatusCard", () => {
  it("renders train number, delay badge, stations, and stale warning", () => {
    const card = {
      train_no: "12951",
      train_name: "Mumbai Rajdhani Express",
      status: "running",
      delay_minutes: 38,
      progress_percent: 42,
      last_crossed_station: { code: "BRC", name: "Vadodara Junction" },
      next_station: { code: "RTM", name: "Ratlam Junction" },
      next_station_eta: "2026-12-05T19:42:00+05:30",
      expected_platform: "4",
      is_stale: true,
    };

    render(
      <MemoryRouter>
        <TrainStatusCard card={card} compact />
      </MemoryRouter>
    );

    expect(screen.getByText("12951")).toBeInTheDocument();
    expect(screen.getByText("+38m Late")).toBeInTheDocument();
    expect(screen.getByText("Vadodara Junction")).toBeInTheDocument();
    expect(screen.getByText("Ratlam Junction")).toBeInTheDocument();
    expect(screen.getByText(/Cached update/i)).toBeInTheDocument();
    expect(screen.getByText(/Full timeline/i)).toBeInTheDocument();
  });

  it("renders CANCELLED badge when train is cancelled", () => {
    render(
      <MemoryRouter>
        <TrainStatusCard
          card={{
            train_no: "12123",
            train_name: "Deccan Queen",
            status: "cancelled",
            delay_minutes: 0,
            progress_percent: 0,
            is_stale: false,
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText("CANCELLED")).toBeInTheDocument();
  });
});
