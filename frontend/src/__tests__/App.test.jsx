import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LoginPage } from "../pages/auth/LoginPage";
import { RiskBadge, DataSourceBadge, OperationalCycleBar, PrototypeDisclaimerBanner } from "../components/StatusBadges";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    login: vi.fn(),
    backendError: "",
  }),
}));

describe("FrostIQ Frontend Components", () => {
  it("renders FrostIQ LoginPage with quick demo fill buttons", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getAllByText(/FrostIQ/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Predict\. Optimize\. Protect\./i)).toBeInTheDocument();
    const fillBtn = screen.getByText(/Manager Portal Demo/i).closest("button");
    fireEvent.click(fillBtn);
    expect(screen.getByPlaceholderText("manager@wintershift.demo").value).toBe("manager@wintershift.demo");
  });

  it("renders pastel RiskBadge, DataSourceBadge, and hides prototype disclaimer when inactive", () => {
    render(
      <div>
        <RiskBadge band="critical" score={84} />
        <DataSourceBadge source="simulated" />
        <OperationalCycleBar activeStep="PROTECT" />
        <PrototypeDisclaimerBanner protectionActive={false} />
      </div>
    );
    expect(screen.getByText(/CRITICAL \(84\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Simulated/i)).toBeInTheDocument();
    expect(screen.getByText("OBSERVE")).toBeInTheDocument();
    expect(screen.getByText("REASSESS")).toBeInTheDocument();
    expect(screen.queryByText(/Prototype Decision-Support/i)).not.toBeInTheDocument();
  });
});
