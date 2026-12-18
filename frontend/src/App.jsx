import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/auth/LoginPage";
import { RegisterPage } from "./pages/auth/RegisterPage";
import { ManagerLayout } from "./layouts/ManagerLayout";
import { WorkerLayout } from "./layouts/WorkerLayout";
import { OverviewPage } from "./pages/manager/OverviewPage";
import { WeatherPage } from "./pages/manager/WeatherPage";
import { WorkforcePage } from "./pages/manager/WorkforcePage";
import { SitesTasksPage } from "./pages/manager/SitesTasksPage";
import { RiskIntelligencePage } from "./pages/manager/RiskIntelligencePage";
import { OptimizationPage } from "./pages/manager/OptimizationPage";
import { ProtectionPage } from "./pages/manager/ProtectionPage";
import { IncidentsAlertsPage } from "./pages/manager/IncidentsAlertsPage";
import { ManagerCopilotPage } from "./pages/manager/ManagerCopilotPage";
import { ReportsAuditPage } from "./pages/manager/ReportsAuditPage";
import { SettingsProfilePage } from "./pages/manager/SettingsProfilePage";
import { WorkerHomePage } from "./pages/worker/WorkerHomePage";
import { WorkerTasksPage } from "./pages/worker/WorkerTasksPage";
import { WorkerPPEPage } from "./pages/worker/WorkerPPEPage";
import { WorkerBreaksSafetyPage } from "./pages/worker/WorkerBreaksSafetyPage";
import { WorkerHazardPage } from "./pages/worker/WorkerHazardPage";
import { WorkerCopilotPage } from "./pages/worker/WorkerCopilotPage";
import { WorkerAlertsProfilePage } from "./pages/worker/WorkerAlertsProfilePage";

function ProtectedRoute({ allowedRoles, children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-arctic-950 flex items-center justify-center text-sky-300 text-sm">
        Loading WinterShift session...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={user.role === "worker" ? "/worker" : "/manager"} replace />;
  }
  return children;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === "worker" ? "/worker" : "/manager"} replace />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        path="/manager"
        element={
          <ProtectedRoute allowedRoles={["admin", "manager", "supervisor"]}>
            <ManagerLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route path="weather" element={<WeatherPage />} />
        <Route path="workforce" element={<WorkforcePage />} />
        <Route path="sites-tasks" element={<SitesTasksPage />} />
        <Route path="risk" element={<RiskIntelligencePage />} />
        <Route path="optimization" element={<OptimizationPage />} />
        <Route path="protection" element={<ProtectionPage />} />
        <Route path="incidents" element={<IncidentsAlertsPage />} />
        <Route path="copilot" element={<ManagerCopilotPage />} />
        <Route path="reports" element={<ReportsAuditPage />} />
        <Route path="settings" element={<SettingsProfilePage />} />
      </Route>

      <Route
        path="/worker"
        element={
          <ProtectedRoute allowedRoles={["worker", "admin", "manager", "supervisor"]}>
            <WorkerLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<WorkerHomePage />} />
        <Route path="tasks" element={<WorkerTasksPage />} />
        <Route path="ppe" element={<WorkerPPEPage />} />
        <Route path="breaks" element={<WorkerBreaksSafetyPage />} />
        <Route path="hazard" element={<WorkerHazardPage />} />
        <Route path="copilot" element={<WorkerCopilotPage />} />
        <Route path="alerts" element={<WorkerAlertsProfilePage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
