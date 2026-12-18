# WinterShift — API Contract (`/api/v1`)

All endpoints return JSON and follow standard HTTP status codes (`200`, `201`, `400`, `401`, `403`, `404`, `409`, `422`, `503`). OpenAPI documentation is served live at `/docs` and `/redoc`.

## 1. Health & System

- `GET /health` — Liveness probe (`status`, `version`, `app_name`).
- `GET /ready` — Readiness probe verifying PostgreSQL connectivity and ML model availability.
- `GET /api/v1/system/status` — Operational metadata, active data modes, AWS integration status, and disclaimer.

## 2. Authentication & Organizations

- `POST /api/v1/auth/register` — Register manager account + organization.
- `POST /api/v1/auth/login` — Authenticate and receive JWT access/refresh tokens + user profile.
- `POST /api/v1/auth/refresh` — Rotate access token using refresh token.
- `GET /api/v1/auth/me` — Current authenticated user profile.
- `GET /api/v1/organizations/current` — Current organization & active industry preset.
- `PATCH /api/v1/organizations/current` — Update industry preset (`construction`, `logistics`, `municipal`) and configurable safety thresholds (Manager only).

## 3. Sites, Workers & Tasks

- `GET /api/v1/sites` | `POST /api/v1/sites` | `GET /api/v1/sites/{site_id}` | `PATCH /api/v1/sites/{site_id}`
- `GET /api/v1/workers` | `POST /api/v1/workers` | `GET /api/v1/workers/{worker_id}` | `PATCH /api/v1/workers/{worker_id}`
- `POST /api/v1/workers/{worker_id}/skills` | `PUT /api/v1/workers/{worker_id}/availability`
- `GET /api/v1/tasks` | `POST /api/v1/tasks` | `GET /api/v1/tasks/{task_id}` | `PATCH /api/v1/tasks/{task_id}`

## 4. Weather Intelligence

- `GET /api/v1/weather/site/{site_id}` — Fetch latest weather (auto-syncs live Open-Meteo if stale, or returns cached/simulated with explicit `data_source` badge).
- `GET /api/v1/weather/site/{site_id}/forecast` — Multi-hour forecast with wind chill & safer window markers.
- `GET /api/v1/weather/site/{site_id}/history` — Historical weather observations stored in PostgreSQL.
- `POST /api/v1/weather/site/{site_id}/simulate` — Explicitly inject labeled `simulated` winter scenario (e.g., extreme cold, dense fog, high wind, blizzard) and automatically trigger risk reassessment + Protection Mode check.
- `POST /api/v1/weather/site/{site_id}/reset-live` — Clear simulated override and re-fetch live Open-Meteo weather.

## 5. Risk Intelligence & Experimental ML

- `POST /api/v1/risk/assess/site/{site_id}` — Run full deterministic + ML assessment across site, tasks, and workers (`OBSERVE → PREDICT → VALIDATE`).
- `GET /api/v1/risk/site/{site_id}/latest` — Latest worker, task, and site risk assessments with explainable factor breakdown & recommendations.
- `GET /api/v1/risk/site/{site_id}/trends` — Time-series risk score trend for charts.
- `GET /api/v1/risk/worker/me` — Authenticated worker's personal risk score, breakdown, and precautions.
- `GET /api/v1/ml/model-info` — Active Random Forest model version, synthetic dataset info, precision, recall, F1-score, confusion matrix, and feature importances.
- `POST /api/v1/ml/retrain` — Regenerate labeled synthetic dataset, retrain Random Forest, evaluate, and version model (Manager only).

## 6. Workforce Optimization & Schedules

- `POST /api/v1/optimization/site/{site_id}/run` — Run Google OR-Tools CP-SAT optimization (returns `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `TIMEOUT`, or `ERROR`, original vs optimized comparison, warming breaks, postponed tasks, risk delta, and explanations).
- `GET /api/v1/schedules/site/{site_id}` — List schedules & history for a site.
- `GET /api/v1/schedules/{schedule_id}` — Schedule details with assignments and breaks.
- `POST /api/v1/schedules/{schedule_id}/approve` — Revalidate hard safety rules and approve/activate schedule (Manager only; rejects if unsafe!).
- `POST /api/v1/schedules/{schedule_id}/reject` — Reject proposed schedule with reason.
- `GET /api/v1/schedules/worker/me` — Worker's personal daily schedule, breaks, and task acknowledgment endpoint (`POST /api/v1/schedules/assignments/{assignment_id}/acknowledge`).

## 7. Protection Mode, PPE, Exposure, Incidents & Alerts

- `GET /api/v1/protection/site/{site_id}` — Active & historical protection events, rule triggers, restricted tasks.
- `POST /api/v1/protection/site/{site_id}/evaluate` — Evaluate site safety rules & activate Protection Mode if violated.
- `POST /api/v1/protection/events/{event_id}/clear` — Authorized safety clearance after reassessment (Manager/Supervisor only; blocked if hard weather/PPE violation still active without remediation).
- `GET /api/v1/ppe/worker/{worker_id}` | `POST /api/v1/ppe/checklist` | `POST /api/v1/ppe/report-missing`
- `GET /api/v1/exposure/worker/{worker_id}` | `POST /api/v1/exposure/log-break`
- `GET /api/v1/incidents` | `POST /api/v1/incidents` | `PATCH /api/v1/incidents/{incident_id}`
- `GET /api/v1/alerts` | `POST /api/v1/alerts/{alert_id}/acknowledge` | `GET /api/v1/notifications`

## 8. Dual AI Voice Copilots

- `POST /api/v1/voice/manager/query` — Manager grounded copilot query (`text`, `language`: `en|hi|hinglish`, `site_id`).
- `POST /api/v1/voice/worker/query` — Worker grounded copilot query (`text`, `language`: `en|hi|hinglish`) — isolated strictly to authenticated worker's data.
- `GET /api/v1/voice/history` — Recent grounded assistant exchanges for current user.

## 9. Reports, Audit & AWS

- `GET /api/v1/reports/site/{site_id}/summary` — Operational, optimization, risk, and protection report.
- `POST /api/v1/reports/site/{site_id}/export` — Export CSV/JSON and optionally archive to S3 via Boto3.
- `GET /api/v1/audit` — Paginated immutable audit logs.
- `POST /api/v1/system/aws-test` — Run verifiable AWS Boto3 integration smoke check (S3/SNS/CloudWatch) and return evidence payload.
