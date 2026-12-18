# WinterShift — Master Requirements & Traceability Matrix

**Product Name:** WinterShift — Intelligent Winter Workforce Management & Safety Platform  
**Tagline:** Predict. Optimize. Protect.  
**Owner & Sole Developer:** Aryan Prajapati (solo full-stack project; previous Person 1 / Person 2 ownership cancelled)  
**Primary Industry:** Construction and Infrastructure (with Logistics & Transportation and Municipal & Public Services presets)  
**Operational Cycle:** `OBSERVE → PREDICT → VALIDATE → OPTIMIZE → COMMUNICATE → PROTECT → REASSESS`  

> [!IMPORTANT]
> **Prototype & Context Note:** WinterShift is an occupational safety **decision-support prototype**, not a certified medical or regulatory safety system. When this repository was initialized in `/Users/aryanprajapati/Desktop/FrostIQ`, no previous codebase or earlier master prompt files were present in the directory or conversation history. Every configurable risk threshold, synthetic ML feature schema, and solver objective weight in this platform is documented openly in [`SAFETY_RULES.md`](./SAFETY_RULES.md) and [`ARCHITECTURE.md`](./ARCHITECTURE.md) and remains configurable per organization/industry.

---

## 1. Authoritative Functional Requirements

| ID | Category | Requirement | Implementation | API | UI | Tests | Status |
|---|---|---|---|---|---|---|---|
| REQ-01 | Auth & RBAC | JWT auth, secure password hashing, Manager & Worker roles, org/site isolation | `backend/app/api/v1/auth.py`, `core/security.py`, `api/deps.py` | `/api/v1/auth/*` | `LoginPage`, `RegisterPage` | `tests/backend/test_auth_and_crud.py` | VERIFIED |
| REQ-02 | Core Entities | Organizations, Sites, Workers, Skills, Availability, Tasks, Requirements | `backend/app/models/domain.py`, `api/v1/{organizations,sites,workers,tasks}.py` | `/api/v1/{organizations,sites,workers,tasks}/*` | `SitesTasksPage`, `WorkforcePage` | `tests/backend/test_auth_and_crud.py` | VERIFIED |
| REQ-03 | Weather Intel | Live weather (Open-Meteo), forecast, history, freshness validation, demo deterioration scenario | `backend/app/services/weather_service.py`, `api/v1/weather.py` | `/api/v1/weather/*` | `WeatherPage`, `OverviewPage` | `tests/backend/test_weather_and_ml.py` | VERIFIED |
| REQ-04 | Deterministic Risk | Explainable 0–100 score, bands (0–24/25–49/50–74/75–100), worker/task/site risk, industry configs | `backend/app/engines/risk/deterministic.py`, `industry_configs/presets.py` | `/api/v1/risk/*` | `RiskIntelligencePage` | `tests/backend/test_weather_and_ml.py` | VERIFIED |
| REQ-05 | ML Risk Pipeline | Synthetic dataset, Random Forest training, precision/recall/F1/confusion matrix, versioning, explainability | `backend/app/engines/risk/ml_pipeline.py`, `scripts/train_ml.py` | `/api/v1/ml/*` | `RiskIntelligencePage` | `tests/backend/test_weather_and_ml.py` | VERIFIED |
| REQ-06 | Workforce Optimizer | Google OR-Tools CP-SAT solver, hard safety constraints, fairness, comparison, approval, reoptimization | `backend/app/engines/optimization/cpsat_solver.py`, `api/v1/optimization.py` | `/api/v1/optimization/*`, `/api/v1/schedules/*` | `OptimizationPage` | `tests/safety/test_safety_and_optimizer.py` | VERIFIED |
| REQ-07 | Protection Mode | Auto-activation on rule violation, PPE checklist, missing-PPE, exposure logs, breaks, authorized clearance | `backend/app/engines/protection/engine.py`, `engines/safety/rules.py` | `/api/v1/protection/*`, `/api/v1/{ppe,exposure}/*` | `ProtectionPage`, `WorkerPPEPage` | `tests/safety/test_safety_and_optimizer.py` | VERIFIED |
| REQ-08 | Incidents & Alerts | Hazard/incident reporting, worker & supervisor alerts, notifications, acknowledgments | `backend/app/api/v1/incidents_alerts.py` | `/api/v1/{incidents,alerts,notifications}/*` | `IncidentsAlertsPage`, `WorkerAlertsProfilePage` | `tests/integration/test_e2e_and_aws.py` | VERIFIED |
| REQ-09 | Dual Voice Copilots | Manager & Worker copilots, EN/HI/Hinglish, Web Speech + SpeechSynthesis + editable transcript + text fallback | `backend/app/voice_assistant/copilot.py`, `api/v1/voice.py` | `/api/v1/voice/*` | `ManagerCopilotPage`, `WorkerCopilotPage` | `tests/backend/test_voice_and_reports.py` | VERIFIED |
| REQ-10 | Manager Portal | All 11 manager screens with Recharts, heatmaps, forms, loading/error/empty states | `frontend/src/pages/manager/*` | All `/api/v1/*` | `ManagerLayout` | `frontend/src/__tests__/App.test.jsx` + Vite build | TESTED |
| REQ-11 | Worker Portal | Mobile-first portal: shift, tasks, schedule, PPE, breaks, hazards, copilot, alerts, profile | `frontend/src/pages/worker/*` | Worker & shared `/api/v1/*` | `WorkerLayout` | `frontend/src/__tests__/App.test.jsx` + Vite build | TESTED |
| REQ-12 | Reports & Audit | Operational reports, CSV/JSON export, immutable audit logs | `backend/app/api/v1/reports_audit.py`, `services/report_service.py` | `/api/v1/{reports,audit}/*` | `ReportsAuditPage` | `tests/backend/test_voice_and_reports.py` | VERIFIED |
| REQ-13 | PostgreSQL & Migrations | Relational schema, Alembic migrations, UTC timestamps, seed script, backup/restore | `backend/alembic/`, `backend/scripts/seed_demo.py`, `scripts/{backup,restore}_db.sh` | `/health`, `/ready` | N/A | Live Postgres restart persistence + `test_aws_service_http_endpoint_and_db_persistence` | VERIFIED |
| REQ-14 | AWS Integration | Boto3 S3/SNS/CloudWatch integration, AWS SAM watchdog, EC2/Docker/Nginx IaC, zero unapproved cost | `backend/app/services/aws_service.py`, `infrastructure/{aws,nginx,sam}/` | `/api/v1/system/aws-test` | `ReportsAuditPage` | `tests/integration/test_e2e_and_aws.py` | VERIFIED (Local) |
| REQ-15 | Security & QA | Input validation, rate limiting, CORS, no hardcoded secrets, pytest + vitest + prod build | `backend/app/core/security.py`, `rate_limit.py`, `tests/` | All endpoints | All pages | Full suite + build | VERIFIED |
