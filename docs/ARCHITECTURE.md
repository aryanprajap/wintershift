# WinterShift — System Architecture

## 1. High-Level Architecture

WinterShift implements a modular, safety-first full-stack architecture aligned with the operational loop:

`OBSERVE (Weather & Site Telemetry) → PREDICT (Deterministic + Experimental RF Risk) → VALIDATE (Safety Rule Gates) → OPTIMIZE (OR-Tools CP-SAT) → COMMUNICATE (Dual Voice Copilots & Alerts) → PROTECT (Protection Mode & PPE/Breaks) → REASSESS (Weather/Hazard Triggered Re-evaluation)`

```
+-------------------------------------------------------------------------+
|                    React 18 + Vite + Tailwind CSS                       |
|   [Manager Portal]              [Worker Mobile-First Portal]            |
|   - Overview / Weather          - Shift / Tasks / PPE Checklist         |
|   - Risk Heatmap & ML           - Exposure & Warming Breaks             |
|   - OR-Tools Optimizer          - Hazard & Missing-PPE Report           |
|   - Protection & Alerts         - Worker Voice Copilot (EN/HI/Hinglish) |
|   - Manager Voice Copilot       - Web Speech API + SpeechSynthesis      |
+------------------------------------+------------------------------------+
                                     | HTTPS / REST JSON (`/api/v1`)
                                     v
+-------------------------------------------------------------------------+
|                  Nginx Reverse Proxy (Production / EC2)                 |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                   FastAPI Backend (Python 3.12 + Uvicorn)               |
|                                                                         |
|  [Auth & RBAC]  [Core CRUD]  [Weather Service (Open-Meteo + Sim)]       |
|  [Deterministic Risk Engine]   [Experimental Random Forest ML]          |
|  [Google OR-Tools CP-SAT Optimizer]   [Protection & Safety Engine]      |
|  [Dual Voice Copilot NLP Engine]   [Reports & Audit Logger]             |
|  [AWS Integration Adapter (Boto3: S3, SNS, CloudWatch)]                 |
+-------------------+-----------------------------------+-----------------+
                    |                                   |
                    v                                   v
+-----------------------------------+   +---------------------------------+
| PostgreSQL 16 (Private Network)   |   | AWS Cloud / Local SAM Harness   |
| - Persistent EBS Volume           |   | - S3 (Reports, Backups, Models) |
| - Alembic Versioned Migrations    |   | - SNS (Critical Safety Alerts)  |
+-----------------------------------+   | - CloudWatch (Telemetry/Logs)   |
                                        | - SAM Lambda Watchdog           |
                                        +---------------------------------+
```

## 2. Backend Module Layout

- `app/core/`: Settings (`pydantic-settings`), JWT & password security (`bcrypt` + `PyJWT`), rate limiting, structured logging, industry presets loader.
- `app/db/`: SQLAlchemy 2.0 session management, base declarative models, Alembic migrations.
- `app/models/` & `app/schemas/`: Normalized relational models and Pydantic v2 validation schemas.
- `app/engines/risk/`:
  - `deterministic.py`: Configurable industry-aware winter hazard scoring (wind chill, ambient cold, visibility/fog, wind speed, precipitation/ice, exposure duration, PPE deficit, task hazard multiplier).
  - `ml_pipeline.py`: Synthetic winter occupational dataset generator + scikit-learn `RandomForestClassifier` & feature importance explainer + versioned `.joblib` persistence.
- `app/engines/optimization/`:
  - `cpsat_solver.py`: Real Google OR-Tools CP-SAT integer/boolean constraint model maximizing safety & task coverage while enforcing certification match, PPE readiness, availability, exposure budgets, shift hours, dependencies, mandatory warming breaks, and site restrictions.
- `app/engines/safety/` & `app/engines/protection/`:
  - Deterministic safety rules gate, automatic Protection Mode escalation, PPE verification, stop-work triggers, authorized clearance workflow.
- `app/voice_assistant/`:
  - Intent parser + entity extractor supporting English, Hindi (Devanagari & transliterated), and Hinglish, strictly grounded in authorized database state for the authenticated user.
- `app/services/aws_service.py`:
  - `boto3` integration for S3, SNS, and CloudWatch with explicit endpoint support for zero-cost local AWS emulation or approved AWS cloud deployment.

## 3. Security Architecture

- `bcrypt` password hashing (salted per user).
- Short-lived JWT access tokens + refresh tokens with `role`, `org_id`, and `user_id` claims.
- Strict tenant (`organization_id`) and role (`manager`, `supervisor`, `worker`, `admin`) dependencies on every protected route.
- Immutable `audit_logs` table capturing logins, schedule approvals, protection activations, safety clearances, and weather simulations.
- Private PostgreSQL binding (`127.0.0.1` locally or private Docker network in deployment).
