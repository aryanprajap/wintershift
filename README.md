# WinterShift — Intelligent Winter Workforce Management & Safety Platform

**Tagline:** *Predict. Optimize. Protect.*  
**Owner & Sole Developer:** Aryan Prajapati  
**Primary Industry:** Construction and Infrastructure (with Logistics & Transportation and Municipal & Public Services presets)

> **Decision-Support Disclaimer:** WinterShift is an occupational safety **decision-support prototype**. Its risk bands (`0-24 Low`, `25-49 Moderate`, `50-74 High`, `75-100 Critical`) are configurable prototype thresholds, and its Random Forest model is trained on explicitly labeled **synthetic data**. Deterministic safety rules always take precedence over experimental ML predictions and productivity optimization.

---

## Core Architecture & Operational Cycle

WinterShift implements the full seven-stage operational cycle:

`OBSERVE → PREDICT → VALIDATE → OPTIMIZE → COMMUNICATE → PROTECT → REASSESS`

1. **Predictive Winter-Risk Intelligence:** Combines live Open-Meteo telemetry (or labeled cached/demo/simulated scenarios), wind chill & ice-risk modeling, worker exposure/PPE state, explainable deterministic 0–100 scoring, and an experimental Scikit-learn Random Forest classifier with precision, recall, F1, confusion matrix, and model versioning.
2. **Intelligent Workforce Optimization (Google OR-Tools CP-SAT):** Constraint-based workforce scheduling enforcing worker certifications, availability, task dependencies, weather cutoffs, PPE compliance, continuous cold exposure limits, mandatory warming breaks, max shift hours, and fairness balancing—with explicit `OPTIMAL`/`FEASIBLE`/`INFEASIBLE`/`TIMEOUT` diagnostics and pre-approval safety revalidation.
3. **Protection Mode & Dual AI Voice Copilots:**
   - **Protection Mode:** Automatic rule-triggered safety stops, PPE checklists, missing-PPE alerts, exposure tracking, warming/hydration breaks, hazard/incident reporting, and authorized supervisor clearance.
   - **Dual Voice Copilots:** Role-isolated Manager and Worker copilots supporting **English**, **Hindi**, and **Hinglish** via Web Speech API + SpeechSynthesis with editable transcripts and text fallback.
4. **AWS Integration:** `boto3` integration for **S3** (reports & snapshots), **SNS** (critical Protection Mode alerts), and **CloudWatch Logs** (telemetry), plus an **AWS SAM** serverless watchdog (`infrastructure/sam/`) and **EC2 + Docker Compose + Nginx + CloudFormation + IAM** deployment stack (`infrastructure/aws/`).

---

## Quick Start (macOS Apple Silicon / Local PostgreSQL)

1. Ensure PostgreSQL 16 is running and database `wintershift` exists.
2. From the repository root (`/Users/aryanprajapati/Desktop/FrostIQ`), run the one-command launcher:
   ```bash
   ./start_dev.sh
   ```
   Or start backend and frontend in **two separate terminals** from the repository root:
   - Terminal 1 (Backend on port `8008`):
     ```bash
     cd /Users/aryanprajapati/Desktop/FrostIQ/backend
     .venv/bin/alembic upgrade head
     .venv/bin/python scripts/seed_demo.py
     .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8008 --reload
     ```
   - Terminal 2 (Frontend on port `5173`):
     ```bash
     cd /Users/aryanprajapati/Desktop/FrostIQ/frontend
     npm run dev
     ```
3. Open `http://localhost:5173`.

### Labelled Demo Accounts

- **Manager:** `manager@wintershift.demo` / `WinterManager#2026`
- **Supervisor:** `supervisor@wintershift.demo` / `WinterSupervisor#2026`
- **Worker (Rohan):** `rohan.worker@wintershift.demo` / `WinterWorker#2026`

---

## Documentation Index

- [`docs/MASTER_REQUIREMENTS.md`](docs/MASTER_REQUIREMENTS.md)
- [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md)
- [`docs/FEATURE_TRACKER.md`](docs/FEATURE_TRACKER.md)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md)
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md)
- [`docs/SAFETY_RULES.md`](docs/SAFETY_RULES.md)
- [`docs/AWS_DEPLOYMENT.md`](docs/AWS_DEPLOYMENT.md)
- [`docs/AWS_COST_PLAN.md`](docs/AWS_COST_PLAN.md)
- [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md)
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)
