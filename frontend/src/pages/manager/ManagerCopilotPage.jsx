import React from "react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../services/api";
import { VoiceCopilotPanel } from "../../components/VoiceCopilotPanel";

export function ManagerCopilotPage() {
  const { selectedSiteId, reloadSites } = useAuth();
  return (
    <VoiceCopilotPanel
      role="manager"
      siteId={selectedSiteId}
      onSubmitQuery={api.queryManagerCopilot}
      onActionCompleted={() => reloadSites()}
    />
  );
}
