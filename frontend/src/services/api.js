import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 15000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("ws_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original?._retry) {
      const refresh = localStorage.getItem("ws_refresh_token");
      if (refresh) {
        original._retry = true;
        try {
          const resp = await axios.post(`${API_BASE}/auth/refresh`, { refresh_token: refresh });
          localStorage.setItem("ws_access_token", resp.data.access_token);
          localStorage.setItem("ws_refresh_token", resp.data.refresh_token);
          original.headers.Authorization = `Bearer ${resp.data.access_token}`;
          return apiClient(original);
        } catch {
          localStorage.removeItem("ws_access_token");
          localStorage.removeItem("ws_refresh_token");
        }
      }
    }
    return Promise.reject(error);
  }
);

export const api = {
  // Auth & Org
  login: (data) => apiClient.post("/auth/login", data).then((r) => r.data),
  register: (data) => apiClient.post("/auth/register", data).then((r) => r.data),
  me: () => apiClient.get("/auth/me").then((r) => r.data),
  getOrg: () => apiClient.get("/organizations/current").then((r) => r.data),
  updateOrg: (data) => apiClient.patch("/organizations/current", data).then((r) => r.data),
  getPresets: () => apiClient.get("/organizations/industry-presets").then((r) => r.data),

  // Sites, Workers, Tasks
  listSites: () => apiClient.get("/sites").then((r) => r.data),
  createSite: (data) => apiClient.post("/sites", data).then((r) => r.data),
  updateSite: (id, data) => apiClient.patch(`/sites/${id}`, data).then((r) => r.data),

  listWorkers: (siteId) => apiClient.get("/workers", { params: siteId ? { site_id: siteId } : {} }).then((r) => r.data),
  createWorker: (data) => apiClient.post("/workers", data).then((r) => r.data),
  updateWorker: (id, data) => apiClient.patch(`/workers/${id}`, data).then((r) => r.data),
  addWorkerSkill: (id, data) => apiClient.post(`/workers/${id}/skills`, data).then((r) => r.data),

  listTasks: (siteId) => apiClient.get("/tasks", { params: siteId ? { site_id: siteId } : {} }).then((r) => r.data),
  createTask: (data) => apiClient.post("/tasks", data).then((r) => r.data),
  updateTask: (id, data) => apiClient.patch(`/tasks/${id}`, data).then((r) => r.data),

  // Weather
  getWeather: (siteId, forceRefresh = false) =>
    apiClient.get(`/weather/site/${siteId}`, { params: { force_refresh: forceRefresh } }).then((r) => r.data),
  getForecast: (siteId) => apiClient.get(`/weather/site/${siteId}/forecast`).then((r) => r.data),
  getWeatherHistory: (siteId) => apiClient.get(`/weather/site/${siteId}/history`).then((r) => r.data),
  simulateWeather: (siteId, data) => apiClient.post(`/weather/site/${siteId}/simulate`, data).then((r) => r.data),
  resetWeatherLive: (siteId) => apiClient.post(`/weather/site/${siteId}/reset-live`).then((r) => r.data),

  // Risk & ML
  assessSiteRisk: (siteId) => apiClient.post(`/risk/assess/site/${siteId}`).then((r) => r.data),
  getLatestSiteRisk: (siteId) => apiClient.get(`/risk/site/${siteId}/latest`).then((r) => r.data),
  getRiskTrends: (siteId) => apiClient.get(`/risk/site/${siteId}/trends`).then((r) => r.data),
  getMyWorkerRisk: () => apiClient.get("/risk/worker/me").then((r) => r.data),
  getMlInfo: () => apiClient.get("/ml/model-info").then((r) => r.data),
  retrainMl: () => apiClient.post("/ml/retrain").then((r) => r.data),

  // Optimization & Schedules
  runOptimization: (siteId, data = {}) => apiClient.post(`/optimization/site/${siteId}/run`, data).then((r) => r.data),
  listSiteSchedules: (siteId) => apiClient.get(`/schedules/site/${siteId}`).then((r) => r.data),
  approveSchedule: (id, reason = "") => apiClient.post(`/schedules/${id}/approve`, { reason }).then((r) => r.data),
  rejectSchedule: (id, reason = "") => apiClient.post(`/schedules/${id}/reject`, { reason }).then((r) => r.data),
  getMySchedule: () => apiClient.get("/schedules/worker/me").then((r) => r.data),
  acknowledgeAssignment: (id) => apiClient.post(`/schedules/assignments/${id}/acknowledge`).then((r) => r.data),

  // Protection, PPE, Exposure
  listProtectionEvents: (siteId) => apiClient.get(`/protection/site/${siteId}`).then((r) => r.data),
  evaluateProtection: (siteId) => apiClient.post(`/protection/site/${siteId}/evaluate`).then((r) => r.data),
  clearProtectionEvent: (eventId, clearance_notes) =>
    apiClient.post(`/protection/events/${eventId}/clear`, { clearance_notes }).then((r) => r.data),
  getWorkerPpe: (workerId) => apiClient.get(`/ppe/worker/${workerId}`).then((r) => r.data),
  submitPpeChecklist: (data) => apiClient.post("/ppe/checklist", data).then((r) => r.data),
  reportMissingPpe: (data) => apiClient.post("/ppe/report-missing", data).then((r) => r.data),
  getWorkerExposure: (workerId) => apiClient.get(`/exposure/worker/${workerId}`).then((r) => r.data),
  logBreak: (data) => apiClient.post("/exposure/log-break", data).then((r) => r.data),

  // Incidents, Alerts, Notifications
  listIncidents: (siteId) => apiClient.get("/incidents", { params: siteId ? { site_id: siteId } : {} }).then((r) => r.data),
  createIncident: (data) => apiClient.post("/incidents", data).then((r) => r.data),
  updateIncident: (id, status, manager_response = undefined) =>
    apiClient
      .patch(`/incidents/${id}`, manager_response !== undefined ? { status, manager_response } : { status })
      .then((r) => r.data),
  listAlerts: (siteId, includeCleared = false) =>
    apiClient
      .get("/alerts", { params: { ...(siteId ? { site_id: siteId } : {}), include_cleared: includeCleared } })
      .then((r) => r.data),
  acknowledgeAlert: (id) => apiClient.post(`/alerts/${id}/acknowledge`).then((r) => r.data),
  respondToAlert: (id, response, acknowledge = true) =>
    apiClient.post(`/alerts/${id}/respond`, { response, acknowledge }).then((r) => r.data),
  clearAlert: (id) => apiClient.post(`/alerts/${id}/clear`).then((r) => r.data),
  clearOldMessages: () => apiClient.post("/alerts/clear-old").then((r) => r.data),
  requestSupervisorAssistance: (siteId, note) =>
    apiClient.post("/alerts/supervisor-assistance", null, { params: { site_id: siteId, note } }).then((r) => r.data),
  listNotifications: (includeCleared = false) =>
    apiClient.get("/notifications", { params: { include_cleared: includeCleared } }).then((r) => r.data),
  markNotificationRead: (id) => apiClient.post(`/notifications/${id}/read`).then((r) => r.data),
  clearNotification: (id) => apiClient.post(`/notifications/${id}/clear`).then((r) => r.data),

  // Voice Copilots (allow extra time for live LLM + cross-region DB queries)
  queryManagerCopilot: (data) => apiClient.post("/voice/manager/query", data, { timeout: 45000 }).then((r) => r.data),
  queryWorkerCopilot: (data) => apiClient.post("/voice/worker/query", data, { timeout: 45000 }).then((r) => r.data),
  confirmVoiceAction: (action_id) => apiClient.post("/voice/actions/confirm", { action_id }).then((r) => r.data),
  cancelVoiceAction: (action_id) => apiClient.post("/voice/actions/cancel", { action_id }).then((r) => r.data),
  getVoiceHistory: () => apiClient.get("/voice/history").then((r) => r.data),

  // Reports, Audit, System/AWS
  getReportSummary: (siteId) => apiClient.get(`/reports/site/${siteId}/summary`).then((r) => r.data),
  exportReport: (siteId, fmt = "json", archive_s3 = true) =>
    apiClient.post(`/reports/site/${siteId}/export`, null, { params: { fmt, archive_s3 } }).then((r) => r.data),
  listAuditLogs: () => apiClient.get("/audit").then((r) => r.data),
  getSystemStatus: () => apiClient.get("/system/status").then((r) => r.data),
  runAwsSelfTest: () => apiClient.post("/system/aws-test").then((r) => r.data),
};
