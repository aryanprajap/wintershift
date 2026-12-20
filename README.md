Here is a clean, to-the-point `README.md` ready to paste into your GitHub repository:

```markdown
# FrostIQ — Winter Workforce Safety & Smart Scheduling Platform

**Predict. Optimize. Protect.**  
FrostIQ is a cloud-native, multi-tenant workforce safety and shift-optimization platform for extreme winter operations. It combines deterministic cold-safety rules, Google OR-Tools CP-SAT scheduling, real-time two-way Manager ↔ Worker alerts, and a bilingual (English / Hindi / Hinglish) Gemini Voice Assistant.

---

## Key Features

### Manager Portal (`/manager`)
- **Overview & Weather**: Live temperature, wind chill, visibility, ice-risk index, 24h forecast, and storm simulation (Open-Meteo).
- **Risk Overview**: Today's scheduled workers dashboard with explainable per-worker risk drivers (exposure vs. limit, wind chill, PPE status).
- **Smart Schedule**: Google OR-Tools CP-SAT optimizer that assigns qualified crew into safe time windows with warming breaks while preserving productivity.
- **Safety & PPE**: Protection Mode holds, one-click stop clearance, precautions checklist, and PPE compliance tracking.
- **Incidents & Live Requests**: Real-time worker help popups with Web Audio chime, two-way replies, and `Open → In Progress → Resolved` incident tracking.
- **Voice Assistant**: Gemini-powered (`gemini-3.5-flash-lite` + smart local fallback) assistant with action confirmation cards to query schedules, add workers, message crew, or log incidents.

### Worker Portal (`/worker`)
- **Shift & Tasks**: Displays active Manager name, live weather, shift status, assigned time windows, task acknowledgement, and 1-tap **Call Manager / Need Help**.
- **Gear, Breaks & Hazard**: Personal PPE checklist, missing-gear reporting, cold-exposure timer with warming-break logging, and quick hazard reporting.
- **Important Messages**: Real-time manager replies, broadcasts, and incident updates with individual/bulk message clearing.
- **Voice Assistant**: Privacy-isolated personal safety assistant explaining precautions in English, Hindi, or Hinglish.

---

## AWS Serverless Architecture

```mermaid
flowchart LR
    U["Manager & Worker Browsers"] -->|HTTPS| AMP["AWS Amplify (React + Vite SPA)"]
    AMP -->|"/api/v1/*"| ECS["Amazon ECS Express Mode (FastAPI :8000)"]
    ECR["Amazon ECR (frostiq-backend)"] -->|Docker Image| ECS
    ECS -->|"SSL (psycopg3)"| NEON["Neon Serverless PostgreSQL 16"]
    ECS -->|"Voice & Actions"| GEM["Google Gemini API"]
    ECS -->|"Forecast & Wind Chill"| OMET["Open-Meteo API"]
```

| Layer | Service / Stack | Purpose |
| :--- | :--- | :--- |
| **Frontend** | AWS Amplify (`ap-south-1`) | Hosts React + Vite SPA over HTTPS CDN |
| **Backend** | Amazon ECS Express Mode | Managed Fargate container (`FastAPI`, `OR-Tools`, `scikit-learn`) with `/health` checks |
| **Container Registry** | Amazon ECR | Stores private `frostiq-backend` Docker images |
| **Database** | Neon Serverless PostgreSQL 16 | Multi-tenant relational DB with Alembic migrations |
| **AI & Weather** | Google Gemini + Open-Meteo | Conversational tool-calling assistant & live meteorological data |

---

## CI/CD Pipeline

```mermaid
flowchart LR
    GIT["Git Push / PR (main)"] --> CI["GitHub Actions: FrostIQ CI"]
    CI -->|"1. Postgres 16 + Alembic + 12 pytest"| BT["Backend Tests"]
    CI -->|"2. npm ci + Vitest + Vite Build"| FT["Frontend Build & Test"]
    CI -->|"3. Dockerfile Verification"| DB["Docker Build Check"]
    GIT -->|"Push to main (backend/**)"| CD_BE["GitHub Actions: Push to AWS ECR"]
    CD_BE --> ECR["Amazon ECR -> ECS Express Mode"]
    GIT -->|"Push to main"| CD_FE["AWS Amplify Auto-Deploy (amplify.yml)"]
```

- **Continuous Integration (`.github/workflows/ci.yml`)**: Runs on every push and PR — provisions PostgreSQL 16, runs `alembic upgrade head`, executes all 12 `pytest` tests (auth/RBAC, safety rules, OR-Tools optimizer, two-way alerts, voice actions), runs Vitest + Vite production build, and validates Dockerfiles.
- **Backend CD (`.github/workflows/deploy-ecr-apprunner.yml`)**: On pushes to `main`, builds `./backend` and pushes `:latest` and `:<sha>` images to Amazon ECR for ECS Express Mode.
- **Frontend CD (`amplify.yml`)**: Automatically builds `frontend/` and deploys `dist/` to AWS Amplify on every push to `main`.

---

## Local Development

### Prerequisites
- Python 3.12+
- Node.js 20+

### 1. Configure Environment
```bash
cp .env.example .env
# Add DATABASE_URL (SQLite or PostgreSQL) and optional COPILOT_API_KEY
```

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_demo.py
uvicorn app.main:app --reload --port 8008
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Run Tests
```bash
# Backend (from repo root)
PYTHONPATH=backend pytest tests/ -v

# Frontend (from frontend/)
npm test
npm run build
```
```
