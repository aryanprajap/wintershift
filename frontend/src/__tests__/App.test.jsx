import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LoginPage } from "../pages/auth/LoginPage";
import { RiskBadge, DataSourceBadge, OperationalCycleBar } from "../components/StatusBadges";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    login: vi.fn(),
    backendError: "",
  }),
}));

describe("WinterShift Frontend Components", () => {
  it("renders LoginPage with labeled demo credentials and fills fields", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Predict\. Optimize\. Protect\./i)).toBeInTheDocument();
    const fillBtn = screen.getByText(/Manager Portal Demo/i).closest("button");
    fireEvent.click(fillBtn);
    expect(screen.getByPlaceholderText("manager@wintershift.demo").value).toBe("manager@wintershift.demo");
  });

  it("renders RiskBadge, DataSourceBadge, and OperationalCycleBar accurately", () => {
    render(
      <div>
        <RiskBadge band="critical" score={84} />
        <DataSourceBadge source="simulated" />
        <OperationalCycleBar activeStep="PROTECT" />
      </div>
    );
    expect(screen.getByText(/CRITICAL \(84\)/i)).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED SCENARIO/i)).toBeInTheDocument();
    expect(screen.getByText("OBSERVE")).toBeInTheDocument();
    expect(screen.getByText("REASSESS")).toBeInTheDocument();
  });
});
