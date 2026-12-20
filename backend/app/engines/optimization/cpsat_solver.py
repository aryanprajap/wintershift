import math
from typing import Any, Dict, List, Optional, Tuple
from ortools.sat.python import cp_model

from app.engines.risk.deterministic import assess_task_risk, assess_worker_risk
from app.industry_configs.presets import get_industry_config
from app.models.domain import Task, WeatherRecord, Worker


def _get_hourly_weather(
    base_weather: WeatherRecord,
    forecasts: List[WeatherRecord],
    hour: int,
    shift_start: int,
) -> WeatherRecord:
    """Match the closest forecast horizon for a given shift hour."""
    if not forecasts:
        return base_weather
    offset = max(0, hour - shift_start)
    closest = min(forecasts, key=lambda f: abs(f.forecast_horizon_hr - offset))
    # Preserve simulated override if active!
    if base_weather.data_source == "simulated":
        return base_weather
    return closest


def _worker_available_at_hour(worker: Worker, hour: int, day_of_week: int) -> bool:
    if not worker.is_active or not worker.is_available_today:
        return False
    if not worker.availability:
        return True
    matching = [a for a in worker.availability if a.day_of_week == day_of_week]
    if not matching:
        return True
    return any(a.is_available and a.start_hour <= hour < a.end_hour for a in matching)


def run_workforce_optimization(
    workers: List[Worker],
    tasks: List[Task],
    current_weather: WeatherRecord,
    forecasts: List[WeatherRecord],
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]] = None,
    shift_start_hour: int = 7,
    shift_end_hour: int = 17,
    timeout_seconds: float = 5.0,
    day_of_week: int = 0,
    previous_task_hours: Optional[Dict[int, int]] = None,
) -> Dict[str, Any]:
    """
    Solve weather-aware winter workforce allocation with Google OR-Tools CP-SAT.
    Enforces hard safety constraints: skills, PPE, availability, weather cutoffs,
    task dependencies, exposure budgets, warming breaks, max shift hours, and fairness.
    """
    cfg = get_industry_config(industry_type, org_overrides)
    thresholds = cfg["thresholds"]
    shift_hours = list(range(shift_start_hour, shift_end_hour))

    if not workers or not tasks or not shift_hours:
        return {
            "solver_status": "INFEASIBLE",
            "status": "infeasible",
            "assignments": [],
            "baseline_avg_risk": 0.0,
            "optimized_avg_risk": 0.0,
            "risk_reduction_pct": 0.0,
            "utilization_pct": 0.0,
            "explanation_summary": "Insufficient workers, tasks, or shift window hours to construct a schedule.",
            "diagnostics": {"reason": "empty_inputs", "blocking_reasons": ["No active workers or pending tasks"]},
        }

    model = cp_model.CpModel()
    active_workers = [w for w in workers if w.is_active]
    eligible_tasks = [t for t in tasks if t.status != "completed"]

    if not active_workers or not eligible_tasks:
        return {
            "solver_status": "INFEASIBLE",
            "status": "infeasible",
            "assignments": [],
            "baseline_avg_risk": 0.0,
            "optimized_avg_risk": 0.0,
            "risk_reduction_pct": 0.0,
            "utilization_pct": 0.0,
            "explanation_summary": "No active workers or open tasks available for scheduling.",
            "diagnostics": {"blocking_reasons": ["All tasks completed or all workers inactive"]},
        }

    task_dur_hours: Dict[int, int] = {
        t.id: max(1, min(len(shift_hours), math.ceil(t.estimated_duration_min / 60)))
        for t in eligible_tasks
    }

    # Precompute safety & skill eligibility and slot risk scores
    assign_vars: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    slot_risk: Dict[Tuple[int, int, int], float] = {}
    task_blocked_reasons: Dict[int, List[str]] = {}
    worker_blocked_reasons: Dict[int, List[str]] = {}

    for worker in active_workers:
        w_reasons = []
        if not worker.is_available_today:
            w_reasons.append("Unavailable today")
        if worker.ppe_compliance_status != "verified":
            w_reasons.append(f"Missing/unverified PPE ({worker.ppe_compliance_status})")
        if worker.current_exposure_min >= worker.max_continuous_exposure_min:
            w_reasons.append("Exposure limit reached; warming break required before outdoor work")
        if w_reasons:
            worker_blocked_reasons[worker.id] = w_reasons

    # Compute baseline unconstrained risk for comparison
    baseline_risks: List[float] = []
    for task in eligible_tasks:
        t_risk_base = assess_task_risk(task, current_weather, industry_type, org_overrides)["score"]
        baseline_risks.append(t_risk_base)

        t_reasons: List[str] = []
        req = task.requirements
        if req and not req.equipment_available:
            t_reasons.append(f"Equipment '{req.required_equipment}' unavailable")
        if task.is_safety_restricted:
            t_reasons.append("Task flagged as safety-restricted under active Protection rules")

        dur_h = task_dur_hours[task.id]
        valid_starts_for_task = 0

        for start_h in shift_hours:
            if start_h + dur_h > shift_end_hour:
                continue
            if start_h < task.allowed_window_start or (start_h + dur_h) > task.allowed_window_end:
                continue

            # Check weather across all hours spanned by this task start
            hour_weathers = [_get_hourly_weather(current_weather, forecasts, hh, shift_start_hour) for hh in range(start_h, start_h + dur_h)]
            weather_safe = True
            for hw in hour_weathers:
                if task.outdoor_exposure_level != "indoor":
                    if task.machinery_involved and hw.wind_speed_kmh > thresholds["machinery_max_wind_kmh"]:
                        weather_safe = False
                        if "Wind exceeds machinery safety limit" not in t_reasons:
                            t_reasons.append("Wind exceeds machinery safety limit")
                    if task.machinery_involved and hw.visibility_m < thresholds["dense_fog_visibility_m"]:
                        weather_safe = False
                        if "Dense fog blocks machinery visibility" not in t_reasons:
                            t_reasons.append("Dense fog blocks machinery visibility")
                    if hw.wind_chill_c <= thresholds["extreme_cold_wind_chill_c"] and task.outdoor_exposure_level in ("high", "extreme"):
                        weather_safe = False
                        if "Extreme wind chill restricts high-exposure outdoor task" not in t_reasons:
                            t_reasons.append("Extreme wind chill restricts high-exposure outdoor task")
                    if req:
                        if hw.visibility_m < req.min_visibility_m:
                            weather_safe = False
                            if "Visibility below task minimum" not in t_reasons:
                                t_reasons.append("Visibility below task minimum")
                        if hw.wind_speed_kmh > req.max_wind_kmh:
                            weather_safe = False
                            if "Wind exceeds task limit" not in t_reasons:
                                t_reasons.append("Wind exceeds task limit")
                        if hw.wind_chill_c < req.min_temp_c:
                            weather_safe = False
                            if "Temperature below task minimum" not in t_reasons:
                                t_reasons.append("Temperature below task minimum")

            if not weather_safe or (req and not req.equipment_available) or task.is_safety_restricted:
                continue

            for worker in active_workers:
                if not worker.is_available_today:
                    continue
                if task.outdoor_exposure_level != "indoor":
                    if worker.ppe_compliance_status != "verified":
                        continue
                    if worker.current_exposure_min >= worker.max_continuous_exposure_min:
                        continue
                    if worker.protection_restricted:
                        continue
                if req:
                    verified_skills = {s.skill_name for s in worker.skills if s.verified}
                    if req.required_skill not in verified_skills:
                        continue
                if not all(_worker_available_at_hour(worker, hh, day_of_week) for hh in range(start_h, start_h + dur_h)):
                    continue

                var = model.new_bool_var(f"a_w{worker.id}_t{task.id}_h{start_h}")
                assign_vars[(worker.id, task.id, start_h)] = var

                # Average combined task + worker risk across spanned hours
                combined_scores = []
                for hw in hour_weathers:
                    wr = assess_worker_risk(worker, hw, industry_type, org_overrides)["score"]
                    tr = assess_task_risk(task, hw, industry_type, org_overrides)["score"]
                    combined_scores.append((wr + tr) / 2.0)
                slot_risk[(worker.id, task.id, start_h)] = round(sum(combined_scores) / len(combined_scores), 1)
                valid_starts_for_task += 1

        if valid_starts_for_task == 0 and not t_reasons:
            t_reasons.append("No qualified, PPE-verified, available workers match task skill & window")
        if t_reasons:
            task_blocked_reasons[task.id] = t_reasons

    # Task scheduling variables: all-or-nothing staffing per task at a single chosen start hour
    task_scheduled: Dict[int, cp_model.IntVar] = {}
    task_start_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    task_chosen_start_expr: Dict[int, cp_model.LinearExpr] = {}

    for task in eligible_tasks:
        t_sched = model.new_bool_var(f"sched_t{task.id}")
        task_scheduled[task.id] = t_sched
        dur_h = task_dur_hours[task.id]
        start_vars_for_t = []
        weighted_hours = []
        for start_h in shift_hours:
            if start_h + dur_h > shift_end_hour:
                continue
            worker_vars_here = [
                assign_vars[(w.id, task.id, start_h)]
                for w in active_workers
                if (w.id, task.id, start_h) in assign_vars
            ]
            if len(worker_vars_here) >= task.min_staff_required:
                ts_h = model.new_bool_var(f"tstart_t{task.id}_h{start_h}")
                task_start_vars[(task.id, start_h)] = ts_h
                start_vars_for_t.append(ts_h)
                weighted_hours.append(start_h * ts_h)
                # If task starts at start_h, assign >= min_staff_required workers (or exact min_staff_required)
                model.add(sum(worker_vars_here) == task.min_staff_required * ts_h)
            else:
                for w_var in worker_vars_here:
                    model.add(w_var == 0)

        if start_vars_for_t:
            model.add(sum(start_vars_for_t) == t_sched)
            task_chosen_start_expr[task.id] = sum(weighted_hours)
        else:
            model.add(t_sched == 0)

    # Task dependency constraint: dependent task starts after parent finishes
    for task in eligible_tasks:
        if task.depends_on_task_id and task.depends_on_task_id in task_scheduled:
            parent_id = task.depends_on_task_id
            model.add(task_scheduled[task.id] <= task_scheduled[parent_id])
            if task.id in task_chosen_start_expr and parent_id in task_chosen_start_expr:
                model.add(
                    task_chosen_start_expr[task.id]
                    >= task_chosen_start_expr[parent_id] + task_dur_hours[parent_id]
                ).only_enforce_if([task_scheduled[task.id], task_scheduled[parent_id]])

    # Worker non-overlap, max shift hours, and mandatory continuous outdoor exposure cap (warming break gap)
    worker_hours_exprs: List[cp_model.IntVar] = []
    for worker in active_workers:
        hourly_work_vars: Dict[int, List[cp_model.IntVar]] = {h: [] for h in shift_hours}
        hourly_outdoor_vars: Dict[int, List[cp_model.IntVar]] = {h: [] for h in shift_hours}

        for (w_id, t_id, start_h), var in assign_vars.items():
            if w_id != worker.id:
                continue
            dur_h = task_dur_hours[t_id]
            task_obj = next(t for t in eligible_tasks if t.id == t_id)
            for hh in range(start_h, start_h + dur_h):
                if hh in hourly_work_vars:
                    hourly_work_vars[hh].append(var)
                    if task_obj.outdoor_exposure_level not in ("indoor", "sheltered"):
                        hourly_outdoor_vars[hh].append(var)

        for h in shift_hours:
            if hourly_work_vars[h]:
                model.add(sum(hourly_work_vars[h]) <= 1)

        # Max shift hours
        all_w_hours = [sum(hourly_work_vars[h]) for h in shift_hours if hourly_work_vars[h]]
        w_total = model.new_int_var(0, int(worker.max_shift_hours), f"whours_{worker.id}")
        if all_w_hours:
            model.add(w_total == sum(all_w_hours))
        else:
            model.add(w_total == 0)
        worker_hours_exprs.append(w_total)

        # Mandatory warming break: prevent continuous outdoor stretches exceeding break cycle
        max_cont_h = max(2, worker.max_continuous_exposure_min // 60)
        window_len = max_cont_h + 1
        if window_len <= len(shift_hours):
            for idx in range(0, len(shift_hours) - window_len + 1):
                win_hours = shift_hours[idx : idx + window_len]
                win_terms = [sum(hourly_outdoor_vars[h]) for h in win_hours if hourly_outdoor_vars[h]]
                if win_terms:
                    model.add(sum(win_terms) <= max_cont_h)

    # Fairness / workload balancing
    max_load = model.new_int_var(0, len(shift_hours), "max_worker_load")
    min_load = model.new_int_var(0, len(shift_hours), "min_worker_load")
    available_worker_loads = [
        worker_hours_exprs[i]
        for i, w in enumerate(active_workers)
        if w.is_available_today and w.ppe_compliance_status == "verified" and not w.protection_restricted
    ]
    if available_worker_loads:
        model.add_max_equality(max_load, available_worker_loads)
        model.add_min_equality(min_load, available_worker_loads)
    else:
        model.add(max_load == 0)
        model.add(min_load == 0)

    # Objective: strongly preserve workforce productivity (schedule all safe eligible tasks),
    # minimize cold/weather risk, balance workload fairly, and keep shift stability.
    objective_terms = []
    for task in eligible_tasks:
        objective_terms.append((task.priority * 2500 + 2000) * task_scheduled[task.id])
    for key, var in assign_vars.items():
        risk_penalty = int(round(slot_risk[key] * 10))
        stability_bonus = 0
        if previous_task_hours and previous_task_hours.get(key[1]) == key[2]:
            stability_bonus = 40
        objective_terms.append((-risk_penalty + stability_bonus) * var)
    objective_terms.append(-60 * (max_load - min_load))
    model.maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timeout_seconds
    solver.parameters.num_search_workers = 4

    try:
        raw_status = solver.solve(model)
    except Exception as exc:
        return {
            "solver_status": "ERROR",
            "status": "infeasible",
            "assignments": [],
            "baseline_avg_risk": round(sum(baseline_risks) / len(baseline_risks), 1) if baseline_risks else 0.0,
            "optimized_avg_risk": 0.0,
            "risk_reduction_pct": 0.0,
            "utilization_pct": 0.0,
            "explanation_summary": f"Solver raised an unexpected execution error: {exc}",
            "diagnostics": {"error": str(exc)},
        }

    status_map = {
        cp_model.OPTIMAL: "OPTIMAL",
        cp_model.FEASIBLE: "FEASIBLE",
        cp_model.INFEASIBLE: "INFEASIBLE",
        cp_model.MODEL_INVALID: "ERROR",
        cp_model.UNKNOWN: "TIMEOUT",
    }
    solver_status = status_map.get(raw_status, "ERROR")
    baseline_avg = round(sum(baseline_risks) / len(baseline_risks), 1) if baseline_risks else 0.0

    if solver_status not in ("OPTIMAL", "FEASIBLE"):
        return {
            "solver_status": solver_status,
            "status": "infeasible",
            "assignments": [],
            "baseline_avg_risk": baseline_avg,
            "optimized_avg_risk": baseline_avg,
            "risk_reduction_pct": 0.0,
            "utilization_pct": 0.0,
            "explanation_summary": (
                "Could not build a safe schedule right now because one or more safety, gear, skill, or weather rules blocked every available slot."
            ),
            "diagnostics": {
                "task_blocked_reasons": task_blocked_reasons,
                "worker_blocked_reasons": worker_blocked_reasons,
            },
        }

    scheduled_assignments: List[Dict[str, Any]] = []
    assigned_risks: List[float] = []
    scheduled_task_ids = set()
    worker_assigned_hours: Dict[int, List[Tuple[int, int, str]]] = {w.id: [] for w in active_workers}

    for (w_id, t_id, start_h), var in assign_vars.items():
        if solver.value(var) == 1:
            dur_h = task_dur_hours[t_id]
            task_obj = next(t for t in eligible_tasks if t.id == t_id)
            r_score = slot_risk[(w_id, t_id, start_h)]
            assigned_risks.append(r_score)
            scheduled_task_ids.add(t_id)
            worker_assigned_hours[w_id].append((start_h, start_h + dur_h, task_obj.outdoor_exposure_level))
            break_note = (
                f"Safe window {start_h:02d}:00–{start_h + dur_h:02d}:00"
                + (" (includes a 15-min warming break mid-task)" if dur_h * 60 > next(w for w in active_workers if w.id == w_id).max_continuous_exposure_min and task_obj.outdoor_exposure_level not in ("indoor", "sheltered") else "")
            )
            scheduled_assignments.append(
                {
                    "worker_id": w_id,
                    "task_id": t_id,
                    "assignment_type": "task",
                    "start_hour": start_h,
                    "end_hour": start_h + dur_h,
                    "risk_score_at_assignment": r_score,
                    "notes": break_note,
                }
            )

    # Insert mandatory warming break blocks after outdoor shifts
    for w_id, blocks in worker_assigned_hours.items():
        outdoor_blocks = sorted([b for b in blocks if b[2] not in ("indoor", "sheltered")])
        for start_h, end_h, _ in outdoor_blocks:
            if end_h < shift_end_hour:
                scheduled_assignments.append(
                    {
                        "worker_id": w_id,
                        "task_id": None,
                        "assignment_type": "warming_break",
                        "start_hour": end_h,
                        "end_hour": min(shift_end_hour, end_h + 1),
                        "risk_score_at_assignment": 5.0,
                        "notes": f"Mandatory {thresholds['mandatory_warming_break_min']}-min shelter warming & hydration break",
                    }
                )

    # Record postponed tasks explicitly for side-by-side comparison
    postponed_count = 0
    for task in eligible_tasks:
        if task.id not in scheduled_task_ids:
            postponed_count += 1
            reasons = task_blocked_reasons.get(
                task.id,
                ["Deferred to safer window to honor worker capacity/fairness and safety constraints"],
            )
            scheduled_assignments.append(
                {
                    "worker_id": None,
                    "task_id": task.id,
                    "assignment_type": "postponed",
                    "start_hour": task.allowed_window_start,
                    "end_hour": task.allowed_window_start + task_dur_hours[task.id],
                    "risk_score_at_assignment": assess_task_risk(task, current_weather, industry_type, org_overrides)["score"],
                    "notes": "; ".join(reasons),
                }
            )

    if not scheduled_task_ids:
        return {
            "solver_status": "INFEASIBLE",
            "status": "infeasible",
            "assignments": scheduled_assignments,
            "baseline_avg_risk": baseline_avg,
            "optimized_avg_risk": baseline_avg,
            "risk_reduction_pct": 0.0,
            "utilization_pct": 0.0,
            "explanation_summary": (
                "No tasks could be safely scheduled without violating hard weather, PPE, skill, or exposure rules. "
                f"All {postponed_count} task(s) were held/postponed."
            ),
            "diagnostics": {
                "task_blocked_reasons": task_blocked_reasons,
                "worker_blocked_reasons": worker_blocked_reasons,
                "postponed_count": postponed_count,
            },
        }

    opt_avg = round(sum(assigned_risks) / len(assigned_risks), 1) if assigned_risks else baseline_avg
    reduction = round(max(0.0, ((baseline_avg - opt_avg) / max(1.0, baseline_avg)) * 100.0), 1)

    total_avail_capacity = sum(
        min(len(shift_hours), int(w.max_shift_hours))
        for w in active_workers
        if w.is_available_today
    )
    used_hours = sum(end - start for blocks in worker_assigned_hours.values() for start, end, _ in blocks)
    util_pct = round((used_hours / max(1, total_avail_capacity)) * 100.0, 1)

    productivity_pct = round((len(scheduled_task_ids) / max(1, len(eligible_tasks))) * 100.0, 1)
    explanation = (
        f"Scheduled {len(scheduled_task_ids)} of {len(eligible_tasks)} tasks ({productivity_pct}% work covered) "
        f"into the safest available time windows"
        + (f", paused {postponed_count} task(s) due to safety limits" if postponed_count else " with zero work lost")
        + f", and lowered average risk from {baseline_avg} to {opt_avg} ({reduction}% safer)."
    )

    return {
        "solver_status": solver_status,
        "status": "draft",
        "assignments": scheduled_assignments,
        "baseline_avg_risk": baseline_avg,
        "optimized_avg_risk": opt_avg,
        "risk_reduction_pct": reduction,
        "utilization_pct": util_pct,
        "explanation_summary": explanation,
        "diagnostics": {
            "scheduled_tasks_count": len(scheduled_task_ids),
            "total_tasks_count": len(eligible_tasks),
            "postponed_tasks_count": postponed_count,
            "productivity_preserved_pct": productivity_pct,
            "task_blocked_reasons": task_blocked_reasons,
            "worker_blocked_reasons": worker_blocked_reasons,
            "solve_time_ms": round(solver.wall_time * 1000, 2),
        },
    }
