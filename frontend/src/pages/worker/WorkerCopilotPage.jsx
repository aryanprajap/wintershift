import React from "react";
import { api } from "../../services/api";
import { VoiceCopilotPanel } from "../../components/VoiceCopilotPanel";

export function WorkerCopilotPage() {
  return <VoiceCopilotPanel role="worker" onSubmitQuery={api.queryWorkerCopilot} />;
}
