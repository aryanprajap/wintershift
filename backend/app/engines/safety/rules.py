from typing import Any, Dict, List

from app.engines.risk.deterministic import assess_site_risk, assess_task_risk, assess_worker_risk
from app.industry_configs.presets import get_industry_config
from app.models.domain import Schedule, Site, Task, WeatherRecord, Worker


def evaluate_site_safety_rules(
    site: Site,
    weather: WeatherRecord,
    workers: List[Worker],
    tasks: List[Task],
    industry_type: str,
    org_overrides: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Evaluate deterministic hard safety rules for a site, its workers, and its tasks.
    Deterministic rules NEVER yield to productivity or experimental ML predictions.
    """
    cfg = get_industry_config(industry_type, org_overrides)
    thresholds = cfg["thresholds"]

    site_risk = assess_site_risk(weather, industry_type, org_overrides)
    violations: List[Dict[str, Any]] = []
    restricted_task_ids: List[int] = []
    restricted_worker_ids: List[int] = []

    if weather.wind_chill_c <= thresholds["extreme_cold_wind_chill_c"]:
        violations.append(
            {
                "rule": "EXTREME_COLD_WIND_CHILL",
                "severity": "critical",
                "message": (
                    f"Wind chill {weather.wind_chill_c}°C breached extreme cold limit "
                    f"({thresholds['extreme_cold_wind_chill_c']}°C)."
                ),
            }
        )

    if weather.visibility_m < thresholds["dense_fog_visibility_m"]:
        violations.append(
            {
                "rule": "DENSE_FOG_LOW_VISIBILITY",
                "severity": "critical",
                "message": (
                    f"Visibility {weather.visibility_m}m is below dense-fog safety cutoff "
                    f"({thresholds['dense_fog_visibility_m']}m)."
                ),
            }
        )

    if weather.wind_speed_kmh >= thresholds["high_wind_kmh"]:
        violations.append(
            {
                "rule": "HIGH_WIND_STOP_ADVISORY",
                "severity": "critical",
                "message": (
                    f"Wind speed {weather.wind_speed_kmh} km/h reached high-wind cutoff "
                    f"({thresholds['high_wind_kmh']} km/h)."
                ),
            }
        )

    if site_risk["score"] >= thresholds["protection_activation_score"]:
        violations.append(
            {
                "rule": "CRITICAL_SITE_RISK_BAND",
                "severity": "critical",
                "message": f"Site risk score {site_risk['score']} entered CRITICAL band (>= 75).",
            }
        )

    for task in tasks:
        if task.outdoor_exposure_level == "indoor":
            continue
        task_blocked = False
        reasons: List[str] = []
        if task.machinery_involved and weather.wind_speed_kmh > thresholds["machinery_max_wind_kmh"]:
            task_blocked = True
            reasons.append(
                f"Machinery wind limit exceeded ({weather.wind_speed_kmh} > {thresholds['machinery_max_wind_kmh']} km/h)"
            )
        if task.machinery_involved and weather.visibility_m < thresholds["dense_fog_visibility_m"]:
            task_blocked = True
            reasons.append(f"Dense fog unsafe for machinery ({weather.visibility_m}m)")
        if task.requirements:
            if weather.visibility_m < task.requirements.min_visibility_m:
                task_blocked = True
                reasons.append(f"Visibility below task min ({task.requirements.min_visibility_m}m)")
            if weather.wind_speed_kmh > task.requirements.max_wind_kmh:
                task_blocked = True
                reasons.append(f"Wind exceeds task max ({task.requirements.max_wind_kmh} km/h)")
            if weather.wind_chill_c < task.requirements.min_temp_c:
                task_blocked = True
                reasons.append(f"Wind chill below task floor ({task.requirements.min_temp_c}°C)")
            if not task.requirements.equipment_available:
                task_blocked = True
                reasons.append("Required winter equipment unavailable")
        if weather.wind_chill_c <= thresholds["extreme_cold_wind_chill_c"] and task.outdoor_exposure_level in (
            "high",
            "extreme",
        ):
            task_blocked = True
            reasons.append("Extreme cold restricts high/extreme outdoor exposure tasks")

        if task_blocked:
            restricted_task_ids.append(task.id)
            violations.append(
                {
                    "rule": "TASK_SAFETY_RESTRICTION",
                    "severity": "high",
                    "task_id": task.id,
                    "message": f"Task '{task.title}' restricted: {'; '.join(reasons)}.",
                }
            )

    for worker in workers:
        if not worker.is_active:
            continue
        w_risk = assess_worker_risk(worker, weather, industry_type, org_overrides)
        if worker.ppe_compliance_status != "verified":
            restricted_worker_ids.append(worker.id)
            violations.append(
                {
                    "rule": "MISSING_REQUIRED_PPE",
                    "severity": "critical",
                    "worker_id": worker.id,
                    "message": f"Worker {worker.full_name} has unverified/missing PPE ({worker.ppe_compliance_status}).",
                }
            )
        if worker.current_exposure_min >= worker.max_continuous_exposure_min:
            restricted_worker_ids.append(worker.id)
            violations.append(
                {
                    "rule": "EXPOSURE_LIMIT_REACHED",
                    "severity": "high",
                    "worker_id": worker.id,
                    "message": (
                        f"Worker {worker.full_name} reached continuous exposure cap "
                        f"({worker.current_exposure_min}/{worker.max_continuous_exposure_min} min); warming break required."
                    ),
                }
            )
        elif w_risk["score"] >= 80.0:
            restricted_worker_ids.append(worker.id)

    has_site_critical = any(
        v["rule"]
        in (
            "EXTREME_COLD_WIND_CHILL",
            "DENSE_FOG_LOW_VISIBILITY",
            "HIGH_WIND_STOP_ADVISORY",
            "CRITICAL_SITE_RISK_BAND",
        )
        for v in violations
    )

    return {
        "site_risk": site_risk,
        "protection_required": has_site_critical or len(restricted_worker_ids) > 0 or len(restricted_task_ids) > 0,
        "site_wide_critical": has_site_critical,
        "violations": violations,
        "restricted_task_ids": sorted(set(restricted_task_ids)),
        "restricted_worker_ids": sorted(set(restricted_worker_ids)),
    }


def validate_schedule_before_approval(
    schedule: Schedule,
    site: Site,
    weather: WeatherRecord,
    workers: List[Worker],
    tasks: List[Task],
    industry_type: str,
    org_overrides: Dict[str, Any] | None = None,
) -> List[str]:
    """
    Revalidate every task assignment in a proposed schedule before allowing manager approval.
    Returns list of hard safety errors; non-empty list MUST block schedule activation.
    """
    safety_eval = evaluate_site_safety_rules(site, weather, workers, tasks, industry_type, org_overrides)
    restricted_tasks = set(safety_eval["restricted_task_ids"])
    workers_by_id = {w.id: w for w in workers}
    tasks_by_id = {t.id: t for t in tasks}
    errors: List[str] = []

    if schedule.solver_status in ("INFEASIBLE", "TIMEOUT", "ERROR"):
        errors.append(f"Cannot approve schedule with solver status '{schedule.solver_status}'.")
        return errors

    active_assignments = [a for a in schedule.assignments if a.assignment_type == "task"]
    if not active_assignments:
        errors.append("Schedule has zero active task assignments.")
        return errors

    for assignment in active_assignments:
        task = tasks_by_id.get(assignment.task_id) if assignment.task_id else None
        worker = workers_by_id.get(assignment.worker_id) if assignment.worker_id else None
        if not task or not worker:
            errors.append("Assignment references invalid worker or task.")
            continue

        if task.id in restricted_tasks or task.is_safety_restricted:
            errors.append(f"Task '{task.title}' is currently safety-restricted under active weather conditions.")

        if not worker.is_available_today or not worker.is_active:
            errors.append(f"Worker '{worker.full_name}' is unavailable.")

        if task.outdoor_exposure_level != "indoor" and worker.ppe_compliance_status != "verified":
            errors.append(f"Worker '{worker.full_name}' is missing verified winter PPE for outdoor task '{task.title}'.")

        if task.outdoor_exposure_level != "indoor" and worker.current_exposure_min >= worker.max_continuous_exposure_min:
            errors.append(
                f"Worker '{worker.full_name}' reached exposure limit and needs a warming break before '{task.title}'."
            )

        if task.requirements:
            verified_skills = {s.skill_name for s in worker.skills if s.verified}
            if task.requirements.required_skill not in verified_skills:
                errors.append(
                    f"Worker '{worker.full_name}' lacks verified certification '{task.requirements.required_skill}'."
                )

    return errors
