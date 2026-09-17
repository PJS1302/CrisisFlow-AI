import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { KpiCard, RiskChip, SeverityChip, FactorBars } from "../components/ui";
import Landing from "../pages/Landing";

describe("KpiCard", () => {
  it("renders title and value", () => {
    render(<KpiCard title="City Risk" value="87%" tone="critical" detail="worst: B" />);
    expect(screen.getByText("City Risk")).toBeTruthy();
    expect(screen.getByText("87%")).toBeTruthy();
    expect(screen.getByText("worst: B")).toBeTruthy();
  });
});

describe("RiskChip", () => {
  it("shows level and score", () => {
    render(<RiskChip level="CRITICAL" score={87.2} />);
    expect(screen.getByText(/CRITICAL · 87/)).toBeTruthy();
  });
});

describe("SeverityChip", () => {
  it("shows severity", () => {
    render(<SeverityChip severity="HIGH" />);
    expect(screen.getByText("HIGH")).toBeTruthy();
  });
});

describe("FactorBars", () => {
  it("renders one row per factor", () => {
    render(<FactorBars factors={[
      { feature: "rainfall", contribution: 0.9 },
      { feature: "vehicle_count", contribution: 0.5 },
    ]} />);
    expect(screen.getByText("rainfall")).toBeTruthy();
    expect(screen.getByText("vehicle_count")).toBeTruthy();
  });
});

describe("Landing page", () => {
  it("renders hero and pipeline steps", () => {
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );
    expect(screen.getByText(/CrisisFlow/)).toBeTruthy();
    expect(screen.getByText(/Open Command Center/)).toBeTruthy();
    expect(screen.getByText(/The demo story/)).toBeTruthy();
  });
});
