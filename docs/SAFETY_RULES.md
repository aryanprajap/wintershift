# WinterShift — Configurable Prototype Safety Rules & Risk Engine Spec

> [!IMPORTANT]
> **Occupational Safety Disclaimer:** These thresholds and scoring weights are **configurable prototype parameters** for decision support in WinterShift. They are NOT certified OSHA/NIOSH/ISO/Indian Factories Act medical thresholds. Site safety officers remain responsible for official stop-work decisions.

---

## 1. Risk Classification Bands (0–100)

| Score Range | Band | Operational Interpretation |
|---|---|---|
| `0 – 24` | **Low** | Standard winter PPE and routine monitoring. |
| `25 – 49` | **Moderate** | Heightened monitoring, scheduled warming breaks, PPE verification required. |
| `50 – 74` | **High** | Restricted outdoor exposure, mandatory warming intervals, supervisor review, task rescheduling recommended. |
| `75 – 100` | **Critical** | Automatic **Protection Mode** activation; high-exposure/machinery tasks blocked; stop-work advisory issued. |

---

## 2. Deterministic Risk Factors (Explainable Breakdown)

1. **Wind Chill / Effective Cold Score (`0–30 pts`):** Computed from ambient temperature & wind speed using standard wind chill formula ($T \le 10^\circ\text{C}$ and $V > 4.8\text{ km/h}$).
   - $\le -15^\circ\text{C}$: `30 pts` | $-15$ to $-5^\circ\text{C}$: `22 pts` | $-5$ to $2^\circ\text{C}$: `14 pts` | $2$ to $8^\circ\text{C}$: `7 pts`.
2. **Visibility & Fog Score (`0–20 pts`):**
   - $< 150\text{ m}$ (dense fog): `20 pts` | $150\text{–}400\text{ m}$: `14 pts` | $400\text{–}1000\text{ m}$: `7 pts`.
3. **Wind & Machinery Hazard Score (`0–15 pts`):**
   - $\ge 50\text{ km/h}$: `15 pts` | $35\text{–}49\text{ km/h}$: `10 pts` | $22\text{–}34\text{ km/h}$: `5 pts` (+ multiplier if crane/height/machinery task).
4. **Precipitation / Ice / Slipperiness (`0–15 pts`):** Driven by snowfall, rain near freezing, humidity + sub-zero surface ice risk index.
5. **Worker Exposure & Fatigue (`0–12 pts`):** Ratio of `current_exposure_min / max_continuous_exposure_min` plus cold tolerance modifier.
6. **PPE Deficit & Task Severity (`0–18 pts`):** Missing required winter PPE immediately adds `15–18 pts` and triggers hard safety restriction.

Total score is clamped to `[0, 100]`, with industry-specific multipliers/overrides stored in `backend/app/industry_configs/`.

---

## 3. Hard Safety Constraints (Never Overridden for Productivity)

1. **Missing Required PPE:** Worker cannot be assigned to an outdoor/cold task and Protection Mode restricts assignment.
2. **Missing Required Certification/Skill:** Optimizer strictly blocks unqualified worker-task assignments.
3. **Exposure Limit Reached (`current_exposure_min >= max_continuous_exposure_min`):** Worker requires mandatory warming break (`>= 15 min` indoor/heated shelter + hydration) before outdoor reassignment.
4. **Extreme Weather Task Restriction:**
   - Dense fog (`visibility_m < 200`): machinery & elevated outdoor tasks restricted.
   - Extreme wind (`wind_speed_kmh >= 45`): crane/height/high-exposure tasks restricted.
   - Severe cold (`wind_chill_c <= -15` or configured industry cutoff): outdoor non-emergency tasks restricted and Protection Mode activates automatically.
5. **Authorized Clearance Rule:** Protection Mode events cannot be deactivated by a worker or bypassed for throughput; clearance requires an authorized Manager/Supervisor after reassessment confirms hazardous triggers are mitigated or tasks remain restricted.
