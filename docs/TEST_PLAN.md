# WinterShift — Comprehensive Test Plan

## 1. Test Suites

| Suite | Directory | Focus |
|---|---|---|
| Backend Unit & API | `tests/backend/` | Auth/JWT, RBAC, tenant isolation, CRUD, weather live/sim fallback, ML metrics/versioning, voice EN/HI/Hinglish grounding, reports & audit logs. |
| Safety & Optimizer Invariants | `tests/safety/` | Deterministic precedence over ML, extreme cold/fog/wind triggers, missing PPE block, unqualified worker block, exposure limit break requirement, OR-Tools infeasibility diagnostics, unauthorized clearance rejection. |
| Integration & Persistence | `tests/integration/` | Full 24-step E2E workflow, PostgreSQL restart/session persistence, Boto3 S3/SNS/CloudWatch local AWS integration, SAM handler invocation. |
| Frontend Tests & Build | `frontend/` | Component/hook unit & integration tests (Vitest) + Vite production bundle build verification. |

## 2. Mandatory Scenario Matrix (27 Scenarios)

1. Normal winter weather
2. Extreme cold
3. Dense fog
4. Low visibility
5. High wind
6. Missing PPE
7. Unqualified worker
8. Worker unavailable
9. Exposure limit reached
10. Mandatory break required
11. Unsafe machinery operation
12. No feasible workforce schedule (explainable `INFEASIBLE` vs `TIMEOUT`)
13. Weather deterioration after schedule approval (reassessment & reoptimization)
14. Protection Mode activation
15. Unauthorized safety clearance (must return `403` / `409`)
16. Hazard reporting
17. Supervisor notification
18. Worker voice assistant (grounded personal scope only)
19. Manager voice assistant (grounded site/workforce scope)
20. Hindi and Hinglish interaction
21. Microphone permission denied (graceful UI fallback to editable text)
22. Weather API unavailable (fallback to cached/demo labeled clearly)
23. Backend API unavailable (graceful UI error banner + retry)
24. Database persistence after restart / fresh session
25. Mobile and desktop responsiveness
26. AWS service integration (S3/SNS/CloudWatch + SAM watchdog verification)
27. Production deployment health (`/health`, `/ready`, production Vite bundle)
