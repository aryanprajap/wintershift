from typing import Any, Dict, List, Optional, Tuple

from app.industry_configs.presets import get_industry_config
from app.models.domain import Task, WeatherRecord, Worker


def classify_risk_band(score: float) -> str:
    if score >= 75.0:
        return "critical"
    if score >= 50.0:
        return "high"
    if score >= 25.0:
        return "moderate"
    return "low"


def score_weather_components(
    weather: WeatherRecord,
    industry_config: Dict[str, Any],
) -> Tuple[Dict[str, float], List[str]]:
    """Compute explainable weather sub-scores and primary hazard flags."""
    thresholds = industry_config["thresholds"]
    weights = industry_config["weights"]
    hazards: List[str] = []

    wc = weather.wind_chill_c
    cold_pts = 0.0
    if wc <= thresholds["extreme_cold_wind_chill_c"]:
        cold_pts = 30.0
        hazards.append(f"Extreme wind chill ({wc}°C <= {thresholds['extreme_cold_wind_chill_c']}°C)")
    elif wc <= -5.0:
        cold_pts = 22.0
        hazards.append(f"Sub-zero cold stress ({wc}°C wind chill)")
    elif wc <= thresholds["moderate_cold_c"]:
        cold_pts = 13.0
    elif wc <= 8.0:
        cold_pts = 6.0
    cold_pts = min(34.0, cold_pts * weights.get("cold_multiplier", 1.0))

    vis = weather.visibility_m
    vis_pts = 0.0
    if vis < thresholds["dense_fog_visibility_m"]:
        vis_pts = 20.0
        hazards.append(f"Dense fog / critically low visibility ({vis} m)")
    elif vis < thresholds["low_visibility_m"]:
        vis_pts = 13.0
        hazards.append(f"Reduced visibility ({vis} m)")
    elif vis < 1200.0:
        vis_pts = 6.0
    vis_pts = min(25.0, vis_pts * weights.get("visibility_multiplier", 1.0))

    wind = weather.wind_speed_kmh
    wind_pts = 0.0
    if wind >= thresholds["high_wind_kmh"]:
        wind_pts = 16.0
        hazards.append(f"High wind speed ({wind} km/h)")
    elif wind >= thresholds["machinery_max_wind_kmh"]:
        wind_pts = 11.0
        hazards.append(f"Elevated wind affecting machinery ({wind} km/h)")
    elif wind >= 22.0:
        wind_pts = 5.0
    wind_pts = min(20.0, wind_pts * weights.get("wind_multiplier", 1.0))

    ice_pts = min(18.0, weather.ice_risk_index * 16.0 * weights.get("ice_multiplier", 1.0))
    if weather.ice_risk_index >= thresholds["ice_risk_threshold"]:
        hazards.append(f"High surface ice / slip risk ({weather.ice_risk_index:.2f})")

    aqi_pts = 0.0
    if weather.aqi and weather.aqi >= 150:
        aqi_pts = 6.0
        hazards.append(f"Elevated winter AQI ({weather.aqi})")
    elif weather.aqi and weather.aqi >= 100:
        aqi_pts = 3.0

    return {
        "wind_chill_cold": round(cold_pts, 1),
        "fog_visibility": round(vis_pts, 1),
        "wind_hazard": round(wind_pts, 1),
        "ice_precipitation": round(ice_pts, 1),
        "aqi_factor": round(aqi_pts, 1),
    }, hazards


def assess_site_risk(
    weather: WeatherRecord,
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute site-level deterministic risk assessment with explainable breakdown."""
    cfg = get_industry_config(industry_type, org_overrides)
    factors, hazards = score_weather_components(weather, cfg)
    total = round(min(100.0, max(0.0, sum(factors.values()))), 1)
    band = classify_risk_band(total)

    recs = []
    if band in ("high", "critical"):
        recs.append("Enforce 15-20 minute heated shelter warming breaks and hydration checks.")
        recs.append("Verify full insulated PPE compliance before outdoor dispatch.")
    if weather.visibility_m < cfg["thresholds"]["dense_fog_visibility_m"]:
        recs.append("Suspend crane, rigging, and low-visibility vehicle movements; activate beacon lighting.")
    if weather.wind_chill_c <= cfg["thresholds"]["extreme_cold_wind_chill_c"]:
        recs.append("Activate Protection Mode and postpone non-essential high-exposure outdoor tasks.")
    if not recs:
        recs.append("Maintain routine winter PPE verification and hourly weather telemetry monitoring.")

    return {
        "score": total,
        "risk_band": band,
        "factors": factors,
        "hazards": hazards,
        "recommendations": recs,
        "disclaimer": cfg["prototype_disclaimer"],
    }


def assess_worker_risk(
    worker: Worker,
    weather: WeatherRecord,
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute worker-specific winter risk score combining telemetry, exposure, tolerance, and PPE."""
    cfg = get_industry_config(industry_type, org_overrides)
    factors, hazards = score_weather_components(weather, cfg)

    exposure_ratio = worker.current_exposure_min / max(1, worker.max_continuous_exposure_min)
    exposure_pts = round(min(18.0, exposure_ratio * 14.0), 1)
    if exposure_ratio >= 1.0:
        hazards.append(
            f"Continuous cold exposure limit reached ({worker.current_exposure_min}/{worker.max_continuous_exposure_min} min)"
        )

    tolerance_mod = {"low": 8.0, "standard": 2.0, "high": -3.0}.get(worker.cold_tolerance_level, 2.0)
    ppe_pts = 0.0
    if worker.ppe_compliance_status != "verified":
        ppe_pts = 18.0
        hazards.append(f"PPE compliance status is '{worker.ppe_compliance_status}'")

    factors["exposure_load"] = exposure_pts
    factors["tolerance_modifier"] = tolerance_mod
    factors["ppe_deficit"] = ppe_pts

    raw_score = sum(factors.values())
    total = round(min(100.0, max(0.0, raw_score)), 1)
    band = classify_risk_band(total)

    recs = []
    if ppe_pts > 0:
        recs.append("Halt outdoor assignment until missing PPE items are issued and verified.")
    if exposure_ratio >= 0.85:
        recs.append(f"Schedule immediate {worker.min_rest_minutes}-minute warming & hydration break.")
    if band == "critical":
        recs.append("Reassign worker to indoor/sheltered duty or activate Protection Mode hold.")
    if not recs:
        recs.append("Worker cleared for cold-weather assignment with standard warming breaks.")

    return {
        "score": total,
        "risk_band": band,
        "factors": factors,
        "hazards": hazards,
        "recommendations": recs,
        "disclaimer": cfg["prototype_disclaimer"],
    }


def assess_task_risk(
    task: Task,
    weather: WeatherRecord,
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute task-specific winter risk score factoring outdoor exposure, machinery, and weather cutoffs."""
    cfg = get_industry_config(industry_type, org_overrides)
    factors, hazards = score_weather_components(weather, cfg)

    exposure_map = {
        "indoor": -25.0,
        "sheltered": -10.0,
        "moderate": 4.0,
        "high": 12.0,
        "extreme": 20.0,
    }
    task_exp_pts = exposure_map.get(task.outdoor_exposure_level, 8.0)
    machinery_pts = 10.0 if task.machinery_involved else 0.0

    cutoff_pts = 0.0
    if task.requirements:
        if weather.visibility_m < task.requirements.min_visibility_m:
            cutoff_pts += 15.0
            hazards.append(
                f"Visibility {weather.visibility_m}m below task minimum {task.requirements.min_visibility_m}m"
            )
        if weather.wind_speed_kmh > task.requirements.max_wind_kmh:
            cutoff_pts += 15.0
            hazards.append(
                f"Wind {weather.wind_speed_kmh} km/h exceeds task limit {task.requirements.max_wind_kmh} km/h"
            )
        if weather.wind_chill_c < task.requirements.min_temp_c:
            cutoff_pts += 14.0
            hazards.append(
                f"Wind chill {weather.wind_chill_c}°C below task floor {task.requirements.min_temp_c}°C"
            )
        if not task.requirements.equipment_available:
            cutoff_pts += 12.0
            hazards.append(f"Required equipment '{task.requirements.required_equipment}' unavailable")

    if task.outdoor_exposure_level == "indoor":
        # Indoor tasks stay low risk unless required equipment is unavailable
        equip_pts = 0.0
        indoor_hazards: List[str] = []
        if task.requirements and not task.requirements.equipment_available:
            equip_pts = 12.0
            indoor_hazards.append(f"Required equipment '{task.requirements.required_equipment}' unavailable")
        factors = {"indoor_baseline": 8.0, "equipment_check": equip_pts}
        hazards = indoor_hazards
        cutoff_pts = equip_pts
    else:
        factors["task_exposure"] = task_exp_pts
        factors["machinery_factor"] = machinery_pts
        factors["threshold_violations"] = cutoff_pts

    total = round(min(100.0, max(0.0, sum(factors.values()))), 1)
    band = classify_risk_band(total)

    recs = []
    if cutoff_pts > 0 or band == "critical":
        recs.append(f"Restrict or postpone '{task.title}' until weather/equipment meets safety cutoffs.")
    elif task.machinery_involved and band == "high":
        recs.append("Require spotter and pre-shift de-icing inspection before machinery operation.")
    else:
        recs.append("Task eligible under standard winter control measures.")

    return {
        "score": total,
        "risk_band": band,
        "factors": factors,
        "hazards": hazards,
        "recommendations": recs,
        "disclaimer": cfg["prototype_disclaimer"],
    }
