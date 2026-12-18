from copy import deepcopy
from typing import Any, Dict


INDUSTRY_PRESETS: Dict[str, Dict[str, Any]] = {
    "construction": {
        "industry_type": "construction",
        "display_name": "Construction & Infrastructure",
        "prototype_disclaimer": (
            "Configurable prototype thresholds for winter construction decision support. "
            "Not a certified OSHA/NIOSH occupational safety standard."
        ),
        "risk_bands": {
            "low": [0, 24],
            "moderate": [25, 49],
            "high": [50, 74],
            "critical": [75, 100],
        },
        "thresholds": {
            "extreme_cold_wind_chill_c": -12.0,
            "moderate_cold_c": 2.0,
            "dense_fog_visibility_m": 200.0,
            "low_visibility_m": 500.0,
            "high_wind_kmh": 42.0,
            "machinery_max_wind_kmh": 35.0,
            "ice_risk_threshold": 0.65,
            "max_continuous_exposure_min": 60,
            "mandatory_warming_break_min": 15,
            "protection_activation_score": 75,
        },
        "weights": {
            "cold_multiplier": 1.1,
            "visibility_multiplier": 1.0,
            "wind_multiplier": 1.15,
            "ice_multiplier": 1.1,
        },
        "standard_ppe": [
            "insulated_thermal_jacket",
            "cold_weather_gloves",
            "slip_resistant_winter_boots",
            "high_vis_vest",
            "hard_hat_with_liner",
        ],
    },
    "logistics": {
        "industry_type": "logistics",
        "display_name": "Logistics & Transportation",
        "prototype_disclaimer": (
            "Configurable prototype thresholds for winter yard & fleet operations. "
            "Not a certified DOT/OSHA occupational safety standard."
        ),
        "risk_bands": {
            "low": [0, 24],
            "moderate": [25, 49],
            "high": [50, 74],
            "critical": [75, 100],
        },
        "thresholds": {
            "extreme_cold_wind_chill_c": -15.0,
            "moderate_cold_c": 0.0,
            "dense_fog_visibility_m": 250.0,
            "low_visibility_m": 600.0,
            "high_wind_kmh": 48.0,
            "machinery_max_wind_kmh": 42.0,
            "ice_risk_threshold": 0.60,
            "max_continuous_exposure_min": 75,
            "mandatory_warming_break_min": 15,
            "protection_activation_score": 75,
        },
        "weights": {
            "cold_multiplier": 0.95,
            "visibility_multiplier": 1.25,
            "wind_multiplier": 1.0,
            "ice_multiplier": 1.25,
        },
        "standard_ppe": [
            "high_vis_insulated_parka",
            "thermal_grip_gloves",
            "anti_slip_cleat_boots",
            "eye_protection",
        ],
    },
    "municipal": {
        "industry_type": "municipal",
        "display_name": "Municipal & Public Services",
        "prototype_disclaimer": (
            "Configurable prototype thresholds for winter municipal crews & utility restoration. "
            "Not a certified occupational safety standard."
        ),
        "risk_bands": {
            "low": [0, 24],
            "moderate": [25, 49],
            "high": [50, 74],
            "critical": [75, 100],
        },
        "thresholds": {
            "extreme_cold_wind_chill_c": -14.0,
            "moderate_cold_c": 1.0,
            "dense_fog_visibility_m": 180.0,
            "low_visibility_m": 450.0,
            "high_wind_kmh": 45.0,
            "machinery_max_wind_kmh": 40.0,
            "ice_risk_threshold": 0.60,
            "max_continuous_exposure_min": 55,
            "mandatory_warming_break_min": 20,
            "protection_activation_score": 75,
        },
        "weights": {
            "cold_multiplier": 1.05,
            "visibility_multiplier": 1.1,
            "wind_multiplier": 1.05,
            "ice_multiplier": 1.15,
        },
        "standard_ppe": [
            "waterproof_thermal_suit",
            "insulated_waterproof_gloves",
            "high_vis_harness",
            "traction_winter_boots",
            "helmet_face_shield",
        ],
    },
}


def get_industry_config(industry_type: str, org_overrides: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Return merged industry risk preset with optional organization-level overrides."""
    base = deepcopy(INDUSTRY_PRESETS.get(industry_type, INDUSTRY_PRESETS["construction"]))
    if org_overrides:
        for section in ("thresholds", "weights"):
            if isinstance(org_overrides.get(section), dict):
                base[section].update(org_overrides[section])
        if isinstance(org_overrides.get("standard_ppe"), list) and org_overrides["standard_ppe"]:
            base["standard_ppe"] = org_overrides["standard_ppe"]
    return base
