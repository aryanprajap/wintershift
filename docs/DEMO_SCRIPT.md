# WinterShift — End-to-End Hackathon Demo Script

**Duration:** ~5 minutes  
**Operational Arc:** `OBSERVE → PREDICT → VALIDATE → OPTIMIZE → COMMUNICATE → PROTECT → REASSESS`

## Step-by-Step Walkthrough

1. **Manager Login:** Sign in to Manager Portal (`manager@wintershift.demo` / `WinterManager#2026`).
2. **Site & Live Weather Observation:** Select **Himachal Tunnel & Viaduct Sector A** (Construction & Infrastructure). Inspect live Open-Meteo telemetry (explicitly tagged `LIVE`) alongside historical records.
3. **Workforce & Tasks Review:** Review seeded workers (certifications, cold tolerance, PPE readiness, exposure minutes) and winter tasks (steel rigging, concrete winter curing, tower crane ops, indoor heating maintenance). Add a worker/task live if desired.
4. **Risk Intelligence & ML Transparency:** Run Risk Assessment (`OBSERVE → PREDICT → VALIDATE`). View site heatmap, explainable 0–100 score breakdown, and experimental Random Forest comparison (with precision, recall, F1, confusion matrix, and deterministic precedence badge).
5. **OR-Tools CP-SAT Workforce Optimization:** Run optimizer. Compare Baseline vs. Optimized schedules (showing risk reduction %, utilization %, mandatory warming breaks, and postponed high-risk tasks).
6. **Manager Voice Copilot:** Ask in English or Hinglish: *"Why did the schedule change and who is highest risk?"* (voice or editable text). Hear synthesized summary backed by real schedule/risk DB rows.
7. **Approve Schedule:** Manager approves eligible schedule (backend revalidates hard safety rules before activation).
8. **Worker Portal (Mobile-First):** Sign in as Worker (`rohan.worker@wintershift.demo` / `WinterWorker#2026`). View assigned shift, acknowledge task, inspect PPE checklist, and ask Worker Copilot in **Hindi / Hinglish**: *"Aaj mera risk aur safety precautions kya hain?"*
9. **Simulated Weather Deterioration:** In Manager Portal, trigger labeled **Simulated Extreme Cold & Dense Fog Deterioration** (`-17°C`, visibility `120 m`, wind `48 km/h`).
10. **Protection Mode & Missing PPE:**
    - Protection Mode activates automatically (`OBSERVE → PROTECT`), restricting tower crane & exposed tasks.
    - Worker reports missing insulated gloves (`Missing PPE`).
    - Manager immediately receives supervisor alert & notification.
11. **Reassessment, Reoptimization & Clearance:** Safety engine reassesses, OR-Tools proposes safe indoor/protected schedule revision, authorized Manager records safety clearance in audit log after conditions normalize, and exports operational report + verifies AWS S3/SNS/CloudWatch evidence.
