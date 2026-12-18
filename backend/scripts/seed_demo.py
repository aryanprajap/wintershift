from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.v1.auth import _ensure_default_roles
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.engines.optimization.cpsat_solver import run_workforce_optimization
from app.engines.risk.deterministic import assess_site_risk, assess_task_risk, assess_worker_risk
from app.engines.risk.ml_pipeline import predict_experimental_risk, train_and_persist_model
from app.industry_configs.presets import get_industry_config
from app.models.domain import (
    Alert,
    Incident,
    MLModelRun,
    Notification,
    Organization,
    PPERecord,
    RiskAssessment,
    Schedule,
    ScheduleAssignment,
    Site,
    Task,
    TaskRequirement,
    User,
    WeatherRecord,
    Worker,
    WorkerAvailability,
    WorkerSkill,
)
from app.services.audit_service import record_audit_log
from app.services.weather_service import compute_ice_risk_index, compute_wind_chill_c


def seed() -> None:
    db = SessionLocal()
    try:
        if db.query(Organization).filter(Organization.name == "Himalayan Infra & ColdWorks (Demo)").first():
            print("Demo seed data already exists; skipping duplicate seed.")
            return

        roles = _ensure_default_roles(db)
        preset = get_industry_config("construction")
        org = Organization(
            name="Himalayan Infra & ColdWorks (Demo)",
            industry_type="construction",
            risk_config_json={"thresholds": preset["thresholds"], "weights": preset["weights"]},
        )
        db.add(org)
        db.flush()

        manager = User(
            organization_id=org.id,
            role_id=roles["manager"].id,
            email="manager@wintershift.demo",
            full_name="Aryan Prajapati",
            password_hash=hash_password("WinterManager#2026"),
            preferred_language="en",
        )
        supervisor = User(
            organization_id=org.id,
            role_id=roles["supervisor"].id,
            email="supervisor@wintershift.demo",
            full_name="Siddharth Rana",
            password_hash=hash_password("WinterSupervisor#2026"),
            preferred_language="hinglish",
        )
        db.add_all([manager, supervisor])
        db.flush()

        site1 = Site(
            organization_id=org.id,
            name="Himachal Tunnel & Viaduct Sector A",
            code="HTV-01",
            city="Manali / Solang Valley",
            latitude=32.2432,
            longitude=77.1892,
            industry_type="construction",
            elevation_m=2050.0,
        )
        site2 = Site(
            organization_id=org.id,
            name="Leh Freight & Cold-Chain Yard",
            code="LFC-02",
            city="Leh",
            latitude=34.1526,
            longitude=77.5771,
            industry_type="logistics",
            elevation_m=3500.0,
        )
        db.add_all([site1, site2])
        db.flush()

        worker_specs = [
            ("WS-101", "Rohan Sharma", "rohan.worker@wintershift.demo", "High-Altitude Crane Rigger", "high", 60, ["crane_rigging", "steel_erection", "general_winter_ops"], "hinglish"),
            ("WS-102", "Vikram Thakur", "vikram.worker@wintershift.demo", "Winter Concrete Technician", "standard", 60, ["concrete_curing", "formwork", "general_winter_ops"], "hi"),
            ("WS-103", "Meera Devi", "meera.worker@wintershift.demo", "Electrical & Heater Specialist", "standard", 65, ["electrical_heating", "indoor_systems", "general_winter_ops"], "en"),
            ("WS-104", "Arjun Negi", "arjun.worker@wintershift.demo", "Heavy Machinery Operator", "high", 55, ["heavy_machinery", "snow_clearing", "general_winter_ops"], "hi"),
            ("WS-105", "Kabir Verma", "kabir.worker@wintershift.demo", "De-Icing & Safety Technician", "low", 45, ["deicing_ops", "site_inspection", "general_winter_ops"], "hinglish"),
        ]

        workers = []
        for idx, (code, name, email, role_title, tol, max_exp, skills, lang) in enumerate(worker_specs):
            u = User(
                organization_id=org.id,
                role_id=roles["worker"].id,
                email=email,
                full_name=name,
                password_hash=hash_password("WinterWorker#2026"),
                preferred_language=lang,
            )
            db.add(u)
            db.flush()
            w = Worker(
                organization_id=org.id,
                site_id=site1.id,
                user_id=u.id,
                employee_code=code,
                full_name=name,
                role_title=role_title,
                phone=f"+91-980000100{idx}",
                cold_tolerance_level=tol,
                max_shift_hours=8.0,
                max_continuous_exposure_min=max_exp,
                current_exposure_min=20 if idx == 0 else (35 if idx == 4 else 10),
                min_rest_minutes=15,
                ppe_compliance_status="verified",
            )
            db.add(w)
            db.flush()
            for sk in skills:
                db.add(WorkerSkill(worker_id=w.id, skill_name=sk, certification_code=f"CERT-{code}-{sk[:4].upper()}", verified=True))
            for dow in range(7):
                db.add(WorkerAvailability(worker_id=w.id, day_of_week=dow, start_hour=7, end_hour=17, is_available=(dow < 6)))
            db.add(
                PPERecord(
                    worker_id=w.id,
                    site_id=site1.id,
                    checklist_json={
                        "insulated_thermal_jacket": True,
                        "cold_weather_gloves": True,
                        "slip_resistant_winter_boots": True,
                        "high_vis_vest": True,
                        "hard_hat_with_liner": True,
                    },
                    all_required_present=True,
                    missing_items_json=[],
                    verified_by_user_id=supervisor.id,
                )
            )
            workers.append(w)

        # Add 2 workers for site 2
        for idx, (code, name, role_title, skills) in enumerate([
            ("WS-201", "Tenzin Dorje", "Yard Forklift Lead", ["heavy_machinery", "general_winter_ops"]),
            ("WS-202", "Neha Rawat", "Cold-Chain Dispatcher", ["indoor_systems", "site_inspection"]),
        ]):
            w2 = Worker(
                organization_id=org.id,
                site_id=site2.id,
                employee_code=code,
                full_name=name,
                role_title=role_title,
                cold_tolerance_level="high",
                max_shift_hours=8.0,
                max_continuous_exposure_min=75,
                current_exposure_min=15,
                ppe_compliance_status="verified",
            )
            db.add(w2)
            db.flush()
            for sk in skills:
                db.add(WorkerSkill(worker_id=w2.id, skill_name=sk, certification_code=f"CERT-{code}", verified=True))

        # Tasks for Site 1
        t1 = Task(
            organization_id=org.id,
            site_id=site1.id,
            title="Approach Road Snow Clearing & Grit Spread",
            description="Clear overnight snow drift and spread anti-skid salt/grit on access ramp.",
            task_type="road_prep",
            priority=5,
            estimated_duration_min=60,
            min_staff_required=1,
            outdoor_exposure_level="moderate",
            machinery_involved=True,
            allowed_window_start=7,
            allowed_window_end=15,
        )
        t2 = Task(
            organization_id=org.id,
            site_id=site1.id,
            title="Viaduct Girder Crane Rigging (Deck 3)",
            description="Rig and hoist prefabricated steel deck girder using tower crane.",
            task_type="crane_rigging",
            priority=5,
            estimated_duration_min=120,
            min_staff_required=1,
            outdoor_exposure_level="high",
            machinery_involved=True,
            allowed_window_start=8,
            allowed_window_end=16,
        )
        t3 = Task(
            organization_id=org.id,
            site_id=site1.id,
            title="Thermal Concrete Pier Curing & Blanket Check",
            description="Install heated curing blankets and verify core temperature sensors.",
            task_type="concrete_curing",
            priority=4,
            estimated_duration_min=120,
            min_staff_required=1,
            outdoor_exposure_level="high",
            machinery_involved=False,
            allowed_window_start=8,
            allowed_window_end=17,
        )
        t4 = Task(
            organization_id=org.id,
            site_id=site1.id,
            title="Tunnel Portal Heating & Control Panel Service",
            description="Inspect indoor warming shelter heaters and backup diesel generators.",
            task_type="electrical_heating",
            priority=4,
            estimated_duration_min=120,
            min_staff_required=1,
            outdoor_exposure_level="indoor",
            machinery_involved=False,
            allowed_window_start=7,
            allowed_window_end=17,
        )
        t5 = Task(
            organization_id=org.id,
            site_id=site1.id,
            title="North Ramp Ice Inspection & Safety Signage",
            description="Check ice accumulation, lighting beacons, and slip hazard signage.",
            task_type="deicing_ops",
            priority=3,
            estimated_duration_min=60,
            min_staff_required=1,
            outdoor_exposure_level="moderate",
            machinery_involved=False,
            allowed_window_start=9,
            allowed_window_end=16,
        )
        db.add_all([t1, t2, t3, t4, t5])
        db.flush()

        # Dependent task ordering: girder rigging depends on road clearing
        t2.depends_on_task_id = t1.id

        db.add_all([
            TaskRequirement(task_id=t1.id, required_skill="heavy_machinery", required_ppe_json=["insulated_thermal_jacket", "cold_weather_gloves", "high_vis_vest"], required_equipment="snow_plow_loader", min_visibility_m=220, max_wind_kmh=42, min_temp_c=-14),
            TaskRequirement(task_id=t2.id, required_skill="crane_rigging", required_ppe_json=["insulated_thermal_jacket", "cold_weather_gloves", "hard_hat_with_liner"], required_equipment="tower_crane_alpha", min_visibility_m=300, max_wind_kmh=34, min_temp_c=-12),
            TaskRequirement(task_id=t3.id, required_skill="concrete_curing", required_ppe_json=["insulated_thermal_jacket", "cold_weather_gloves", "slip_resistant_winter_boots"], required_equipment="thermal_blankets", min_visibility_m=150, max_wind_kmh=42, min_temp_c=-14),
            TaskRequirement(task_id=t4.id, required_skill="electrical_heating", required_ppe_json=["insulated_thermal_jacket"], required_equipment="multimeter_heater_kit", min_visibility_m=50, max_wind_kmh=70, min_temp_c=-25),
            TaskRequirement(task_id=t5.id, required_skill="deicing_ops", required_ppe_json=["slip_resistant_winter_boots", "high_vis_vest", "cold_weather_gloves"], required_equipment="deicing_sprayer", min_visibility_m=180, max_wind_kmh=42, min_temp_c=-13),
        ])

        # Seed labeled demo weather + 24h forecast windows (morning coldest, midday warmer)
        now = datetime.now(timezone.utc)
        base_temp = -2.5
        base_wind = 18.0
        w_rec = WeatherRecord(
            site_id=site1.id,
            recorded_at=now,
            temperature_c=base_temp,
            feels_like_c=compute_wind_chill_c(base_temp, base_wind),
            wind_chill_c=compute_wind_chill_c(base_temp, base_wind),
            wind_speed_kmh=base_wind,
            humidity_pct=76.0,
            visibility_m=1400.0,
            precipitation_mm=0.0,
            snowfall_cm=0.4,
            ice_risk_index=compute_ice_risk_index(base_temp, 76.0, 0.0, 0.4),
            aqi=52,
            condition_summary="Cold Mountain Overcast (Demo Seed Baseline)",
            data_source="demo",
            is_forecast=False,
            forecast_horizon_hr=0,
        )
        db.add(w_rec)

        for idx, (hr, tc, wk, vis) in enumerate([
            (0, -4.0, 22.0, 750.0),
            (3, -1.5, 16.0, 1600.0),
            (6, 1.5, 12.0, 2800.0),
            (9, -1.0, 18.0, 1900.0),
            (12, -5.0, 24.0, 900.0),
        ]):
            db.add(
                WeatherRecord(
                    site_id=site1.id,
                    recorded_at=now + timedelta(hours=hr),
                    temperature_c=tc,
                    feels_like_c=compute_wind_chill_c(tc, wk),
                    wind_chill_c=compute_wind_chill_c(tc, wk),
                    wind_speed_kmh=wk,
                    humidity_pct=74.0,
                    visibility_m=vis,
                    precipitation_mm=0.0,
                    snowfall_cm=0.2 if tc < 0 else 0.0,
                    ice_risk_index=compute_ice_risk_index(tc, 74.0, 0.0, 0.2 if tc < 0 else 0.0),
                    condition_summary="Seeded Forecast Window",
                    data_source="demo",
                    is_forecast=True,
                    forecast_horizon_hr=hr,
                )
            )

        # Site 2 demo baseline weather
        db.add(
            WeatherRecord(
                site_id=site2.id,
                recorded_at=now,
                temperature_c=-7.0,
                feels_like_c=compute_wind_chill_c(-7.0, 14.0),
                wind_chill_c=compute_wind_chill_c(-7.0, 14.0),
                wind_speed_kmh=14.0,
                humidity_pct=58.0,
                visibility_m=3200.0,
                precipitation_mm=0.0,
                snowfall_cm=0.0,
                ice_risk_index=0.35,
                aqi=44,
                condition_summary="Crisp High-Altitude Cold (Demo Seed)",
                data_source="demo",
                is_forecast=False,
                forecast_horizon_hr=0,
            )
        )
        db.commit()

        # Train & record ML model
        ml_metrics = train_and_persist_model()
        db.add(
            MLModelRun(
                model_version=ml_metrics["model_version"],
                dataset_source=ml_metrics["dataset_source"],
                sample_count=ml_metrics["sample_count"],
                precision_score=ml_metrics["precision_score"],
                recall_score=ml_metrics["recall_score"],
                f1_score=ml_metrics["f1_score"],
                accuracy_score=ml_metrics["accuracy_score"],
                confusion_matrix_json=ml_metrics["confusion_matrix_json"],
                feature_importances_json=ml_metrics["feature_importances_json"],
                artifact_path=ml_metrics["artifact_path"],
            )
        )

        # Initial risk assessment for site1
        site_det = assess_site_risk(w_rec, site1.industry_type)
        site1.latest_risk_score = site_det["score"]
        site1.latest_risk_band = site_det["risk_band"]
        site_ml = predict_experimental_risk(
            {
                "wind_chill_c": w_rec.wind_chill_c,
                "wind_speed_kmh": w_rec.wind_speed_kmh,
                "visibility_m": w_rec.visibility_m,
                "humidity_pct": w_rec.humidity_pct,
                "ice_risk_index": w_rec.ice_risk_index,
                "exposure_ratio": 0.35,
                "ppe_verified": 1,
                "machinery_involved": 1,
                "outdoor_level_num": 3,
            }
        )
        db.add(
            RiskAssessment(
                organization_id=org.id,
                site_id=site1.id,
                scope="site",
                deterministic_score=site_det["score"],
                risk_band=site_det["risk_band"],
                ml_predicted_band=site_ml["ml_predicted_band"],
                ml_confidence=site_ml["ml_confidence"],
                ml_model_version=site_ml["ml_model_version"],
                factor_breakdown_json={"factors": site_det["factors"], "hazards": site_det["hazards"]},
                recommendations_json=site_det["recommendations"],
                data_source="demo",
            )
        )

        # Run initial OR-Tools optimization & approve baseline schedule
        forecasts = db.query(WeatherRecord).filter(WeatherRecord.site_id == site1.id, WeatherRecord.is_forecast.is_(True)).all()
        s1_workers = db.query(Worker).filter(Worker.site_id == site1.id).all()
        s1_tasks = db.query(Task).filter(Task.site_id == site1.id).all()
        opt = run_workforce_optimization(s1_workers, s1_tasks, w_rec, forecasts, site1.industry_type)
        sched = Schedule(
            organization_id=org.id,
            site_id=site1.id,
            created_by_user_id=manager.id,
            approved_by_user_id=manager.id,
            solver_status=opt["solver_status"],
            status="approved" if opt["solver_status"] in ("OPTIMAL", "FEASIBLE") else "infeasible",
            baseline_avg_risk=opt["baseline_avg_risk"],
            optimized_avg_risk=opt["optimized_avg_risk"],
            risk_reduction_pct=opt["risk_reduction_pct"],
            utilization_pct=opt["utilization_pct"],
            explanation_summary=opt["explanation_summary"],
            diagnostics_json=opt["diagnostics"],
            approved_at=now,
        )
        db.add(sched)
        db.flush()
        for a in opt["assignments"]:
            db.add(
                ScheduleAssignment(
                    schedule_id=sched.id,
                    worker_id=a["worker_id"],
                    task_id=a["task_id"],
                    assignment_type=a["assignment_type"],
                    start_hour=a["start_hour"],
                    end_hour=a["end_hour"],
                    risk_score_at_assignment=a["risk_score_at_assignment"],
                    notes=a["notes"],
                )
            )

        db.add(
            Incident(
                organization_id=org.id,
                site_id=site1.id,
                reported_by_user_id=supervisor.id,
                worker_id=workers[4].id,
                incident_type="slip_ice",
                severity="moderate",
                title="Black ice patch reported near North Ramp Gate (Demo)",
                description="Early morning frost glaze observed near vehicle turn-around. De-icing scheduled.",
                status="open",
            )
        )
        db.add(
            Alert(
                organization_id=org.id,
                site_id=site1.id,
                target_role="manager",
                severity="moderate",
                title="Morning Cold Advisory — Sector A",
                message="Sub-zero temperatures with frost patches detected. Verify slip-resistant boots before shift dispatch.",
            )
        )
        db.add(
            Notification(
                user_id=manager.id,
                channel="in_app",
                title="WinterShift Demo Workspace Initialized",
                body="Seeded Himalayan Infra & ColdWorks demo sites, workers, ML baseline, and initial OR-Tools schedule.",
            )
        )
        record_audit_log(
            db=db,
            organization_id=org.id,
            actor_user_id=manager.id,
            action="DEMO_DATA_SEEDED",
            resource_type="organization",
            resource_id=org.id,
            details={"sites": 2, "workers_site1": 5, "tasks_site1": 5},
        )
        db.commit()
        print("WinterShift demo seed completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
