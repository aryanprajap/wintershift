from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site
from app.engines.protection.engine import evaluate_and_apply_protection
from app.engines.risk.deterministic import assess_site_risk, assess_task_risk, assess_worker_risk
from app.engines.risk.ml_pipeline import predict_experimental_risk
from app.models.domain import RiskAssessment, Task, User, Worker
from app.schemas.domain import RiskAssessmentOut
from app.services.aws_service import aws_service
from app.services.weather_service import get_latest_site_weather, sync_live_weather_for_site
from app.db.session import get_db

router = APIRouter(prefix="/risk", tags=["Risk Intelligence"])

OUTDOOR_MAP = {"indoor": 0, "sheltered": 1, "moderate": 2, "high": 3, "extreme": 4}


@router.post("/assess/site/{site_id}")
async def run_site_risk_assessment(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    if not weather:
        weather = await sync_live_weather_for_site(db, site)

    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
    workers = (
        db.query(Worker)
        .options(joinedload(Worker.skills))
        .filter(Worker.site_id == site.id, Worker.is_active.is_(True))
        .all()
    )
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()

    site_det = assess_site_risk(weather, site.industry_type, org_cfg)
    site_ml = predict_experimental_risk(
        {
            "wind_chill_c": weather.wind_chill_c,
            "wind_speed_kmh": weather.wind_speed_kmh,
            "visibility_m": weather.visibility_m,
            "humidity_pct": weather.humidity_pct,
            "ice_risk_index": weather.ice_risk_index,
            "exposure_ratio": 0.5,
            "ppe_verified": 1,
            "machinery_involved": 1 if any(t.machinery_involved for t in tasks) else 0,
            "outdoor_level_num": 3,
        }
    )

    site_rec = RiskAssessment(
        organization_id=site.organization_id,
        site_id=site.id,
        scope="site",
        deterministic_score=site_det["score"],
        risk_band=site_det["risk_band"],
        ml_predicted_band=site_ml["ml_predicted_band"],
        ml_confidence=site_ml["ml_confidence"],
        ml_model_version=site_ml["ml_model_version"],
        factor_breakdown_json={"factors": site_det["factors"], "hazards": site_det["hazards"]},
        recommendations_json=site_det["recommendations"],
        data_source=weather.data_source,
    )
    db.add(site_rec)

    worker_recs = []
    for w in workers:
        w_det = assess_worker_risk(w, weather, site.industry_type, org_cfg)
        w_ml = predict_experimental_risk(
            {
                "wind_chill_c": weather.wind_chill_c,
                "wind_speed_kmh": weather.wind_speed_kmh,
                "visibility_m": weather.visibility_m,
                "humidity_pct": weather.humidity_pct,
                "ice_risk_index": weather.ice_risk_index,
                "exposure_ratio": w.current_exposure_min / max(1, w.max_continuous_exposure_min),
                "ppe_verified": 1 if w.ppe_compliance_status == "verified" else 0,
                "machinery_involved": 0,
                "outdoor_level_num": 3,
            }
        )
        ra = RiskAssessment(
            organization_id=site.organization_id,
            site_id=site.id,
            worker_id=w.id,
            scope="worker",
            deterministic_score=w_det["score"],
            risk_band=w_det["risk_band"],
            ml_predicted_band=w_ml["ml_predicted_band"],
            ml_confidence=w_ml["ml_confidence"],
            ml_model_version=w_ml["ml_model_version"],
            factor_breakdown_json={"factors": w_det["factors"], "hazards": w_det["hazards"]},
            recommendations_json=w_det["recommendations"],
            data_source=weather.data_source,
        )
        db.add(ra)
        worker_recs.append(ra)

    task_recs = []
    for t in tasks:
        t_det = assess_task_risk(t, weather, site.industry_type, org_cfg)
        t_ml = predict_experimental_risk(
            {
                "wind_chill_c": weather.wind_chill_c,
                "wind_speed_kmh": weather.wind_speed_kmh,
                "visibility_m": weather.visibility_m,
                "humidity_pct": weather.humidity_pct,
                "ice_risk_index": weather.ice_risk_index,
                "exposure_ratio": 0.6,
                "ppe_verified": 1,
                "machinery_involved": 1 if t.machinery_involved else 0,
                "outdoor_level_num": OUTDOOR_MAP.get(t.outdoor_exposure_level, 3),
            }
        )
        ra = RiskAssessment(
            organization_id=site.organization_id,
            site_id=site.id,
            task_id=t.id,
            scope="task",
            deterministic_score=t_det["score"],
            risk_band=t_det["risk_band"],
            ml_predicted_band=t_ml["ml_predicted_band"],
            ml_confidence=t_ml["ml_confidence"],
            ml_model_version=t_ml["ml_model_version"],
            factor_breakdown_json={"factors": t_det["factors"], "hazards": t_det["hazards"]},
            recommendations_json=t_det["recommendations"],
            data_source=weather.data_source,
        )
        db.add(ra)
        task_recs.append(ra)

    db.commit()
    db.refresh(site_rec)
    for r in worker_recs + task_recs:
        db.refresh(r)

    prot = evaluate_and_apply_protection(
        db=db,
        site=site,
        weather=weather,
        workers=workers,
        tasks=tasks,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        actor_user_id=current_user.id,
    )
    aws_service.emit_telemetry(
        "risk_assessment_completed",
        {"site_id": site.id, "site_score": site_det["score"], "band": site_det["risk_band"]},
    )

    return {
        "site_assessment": RiskAssessmentOut.model_validate(site_rec),
        "worker_assessments": [RiskAssessmentOut.model_validate(r) for r in worker_recs],
        "task_assessments": [RiskAssessmentOut.model_validate(r) for r in task_recs],
        "protection_status": prot,
        "deterministic_precedence_note": "Deterministic safety rules always override experimental ML predictions.",
    }


@router.get("/site/{site_id}/latest")
def get_latest_site_risks(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    site_ra = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.site_id == site.id, RiskAssessment.scope == "site")
        .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
        .first()
    )
    workers = db.query(Worker).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
    tasks = db.query(Task).filter(Task.site_id == site.id).all()

    worker_latest = []
    for w in workers:
        ra = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.site_id == site.id, RiskAssessment.worker_id == w.id, RiskAssessment.scope == "worker")
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        if ra:
            worker_latest.append({"worker_name": w.full_name, "employee_code": w.employee_code, "assessment": RiskAssessmentOut.model_validate(ra)})

    task_latest = []
    for t in tasks:
        ra = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.site_id == site.id, RiskAssessment.task_id == t.id, RiskAssessment.scope == "task")
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        if ra:
            task_latest.append({"task_title": t.title, "outdoor_exposure_level": t.outdoor_exposure_level, "assessment": RiskAssessmentOut.model_validate(ra)})

    return {
        "site_assessment": RiskAssessmentOut.model_validate(site_ra) if site_ra else None,
        "worker_assessments": worker_latest,
        "task_assessments": task_latest,
        "deterministic_precedence_note": "Prototype decision-support bands (0-24 Low, 25-49 Moderate, 50-74 High, 75-100 Critical). Deterministic rules override ML.",
    }


@router.get("/site/{site_id}/trends")
def get_site_risk_trends(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.site_id == site.id, RiskAssessment.scope == "site")
        .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
        .limit(20)
        .all()
    )
    rows.reverse()
    return [RiskAssessmentOut.model_validate(r) for r in rows]


@router.get("/worker/me")
def get_my_worker_risk(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = current_user.worker_profile
    if not worker:
        raise HTTPException(status_code=404, detail="No worker profile linked to this user.")
    site = get_org_site(worker.site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
    if not weather:
        return {"worker": worker.full_name, "score": 0.0, "risk_band": "low", "factors": {}, "recommendations": []}
    det = assess_worker_risk(worker, weather, site.industry_type, org_cfg)
    return {"worker": worker.full_name, "site_name": site.name, "data_source": weather.data_source, **det}
