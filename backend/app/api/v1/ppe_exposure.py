from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site
from app.db.session import get_db
from app.engines.protection.engine import evaluate_and_apply_protection
from app.models.domain import Alert, ExposureLog, Incident, Notification, PPERecord, Task, User, Worker
from app.schemas.domain import BreakLogRequest, MissingPPERequest, PPEChecklistRequest
from app.services.audit_service import record_audit_log
from app.services.aws_service import aws_service
from app.services.weather_service import get_latest_site_weather

router = APIRouter(tags=["PPE & Exposure Tracking"])


@router.get("/ppe/worker/{worker_id}")
def get_worker_ppe_history(
    worker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Forbidden.")

    records = (
        db.query(PPERecord)
        .filter(PPERecord.worker_id == worker.id)
        .order_by(desc(PPERecord.recorded_at))
        .limit(10)
        .all()
    )
    return {"worker_id": worker.id, "ppe_compliance_status": worker.ppe_compliance_status, "records": records}


@router.post("/ppe/checklist")
def submit_ppe_checklist(
    payload: PPEChecklistRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .filter(Worker.id == payload.worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Cannot submit PPE checklist for another worker.")

    site = get_org_site(payload.site_id, current_user, db)
    missing = [item for item, ok in payload.checklist.items() if not ok]
    all_ok = len(missing) == 0

    rec = PPERecord(
        worker_id=worker.id,
        site_id=site.id,
        checklist_json=payload.checklist,
        all_required_present=all_ok,
        missing_items_json=missing,
        verified_by_user_id=current_user.id,
    )
    db.add(rec)
    worker.ppe_compliance_status = "verified" if all_ok else "missing_ppe"
    if all_ok and current_user.id != worker.user_id and worker.user_id:
        db.add(
            Notification(
                user_id=worker.user_id,
                channel="in_app",
                title="Safety gear verified",
                body=f"{current_user.full_name} verified your winter PPE checklist. You are cleared for outdoor tasks.",
            )
        )
    elif current_user.id == worker.user_id:
        managers = db.query(User).filter(User.organization_id == site.organization_id, User.is_active.is_(True)).all()
        for mgr in managers:
            if mgr.role and mgr.role.name in ("admin", "manager", "supervisor"):
                db.add(
                    Notification(
                        user_id=mgr.id,
                        channel="in_app",
                        title=f"PPE check completed — {worker.full_name}",
                        body="All winter gear verified." if all_ok else f"Missing: {', '.join(missing)}",
                    )
                )
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="PPE_CHECKLIST_SUBMITTED",
        resource_type="worker",
        resource_id=worker.id,
        details={"all_ok": all_ok, "missing": missing},
    )
    db.commit()

    weather = get_latest_site_weather(db, site.id)
    if weather:
        workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id).all()
        tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
        org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
        evaluate_and_apply_protection(db, site, weather, workers, tasks, site.industry_type, org_cfg, current_user.id)

    return {"worker_id": worker.id, "ppe_compliance_status": worker.ppe_compliance_status, "missing_items": missing}


@router.post("/ppe/report-missing")
def report_missing_ppe(
    payload: MissingPPERequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        current_user.worker_profile
        if payload.worker_id is None
        else db.query(Worker)
        .filter(Worker.id == payload.worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker profile not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Forbidden.")

    site = get_org_site(payload.site_id or worker.site_id, current_user, db)
    worker.ppe_compliance_status = "missing_ppe"
    worker.protection_restricted = True

    rec = PPERecord(
        worker_id=worker.id,
        site_id=site.id,
        checklist_json={item: False for item in payload.missing_items},
        all_required_present=False,
        missing_items_json=payload.missing_items,
        verified_by_user_id=current_user.id,
    )
    db.add(rec)

    inc = Incident(
        organization_id=site.organization_id,
        site_id=site.id,
        reported_by_user_id=current_user.id,
        worker_id=worker.id,
        incident_type="missing_ppe",
        severity="high",
        title=f"Missing PPE Reported: {worker.full_name}",
        description=f"Missing items: {', '.join(payload.missing_items)}. {payload.notes}".strip(),
    )
    db.add(inc)

    alert = Alert(
        organization_id=site.organization_id,
        site_id=site.id,
        target_role="manager",
        related_user_id=current_user.id,
        alert_type="missing_ppe",
        severity="critical",
        title=f"Missing PPE — {worker.full_name}",
        message=f"[{site.name}] {worker.full_name} is missing: {', '.join(payload.missing_items)}. Outdoor duty paused.",
    )
    db.add(alert)

    managers = db.query(User).filter(User.organization_id == site.organization_id, User.is_active.is_(True)).all()
    for mgr in managers:
        if mgr.role and mgr.role.name in ("admin", "manager", "supervisor"):
            db.add(Notification(user_id=mgr.id, channel="in_app", title=alert.title, body=alert.message))

    record_audit_log(
        db=db,
        organization_id=site.organization_id,
        actor_user_id=current_user.id,
        action="MISSING_PPE_REPORTED",
        resource_type="worker",
        resource_id=worker.id,
        details={"missing_items": payload.missing_items},
    )
    db.commit()

    weather = get_latest_site_weather(db, site.id)
    if weather:
        workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id).all()
        tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
        org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
        evaluate_and_apply_protection(db, site, weather, workers, tasks, site.industry_type, org_cfg, current_user.id)

    aws_service.publish_safety_alert(alert.title, alert.message, {"worker_id": worker.id, "site_id": site.id})
    return {"status": "restricted", "worker_id": worker.id, "missing_items": payload.missing_items, "alert_title": alert.title}


@router.get("/exposure/worker/{worker_id}")
def get_worker_exposure_logs(
    worker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Forbidden.")

    logs = (
        db.query(ExposureLog)
        .filter(ExposureLog.worker_id == worker.id)
        .order_by(desc(ExposureLog.recorded_at))
        .limit(20)
        .all()
    )
    return {
        "worker_id": worker.id,
        "current_exposure_min": worker.current_exposure_min,
        "max_continuous_exposure_min": worker.max_continuous_exposure_min,
        "logs": logs,
    }


@router.post("/exposure/log-break")
def log_exposure_or_break(
    payload: BreakLogRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        current_user.worker_profile
        if payload.worker_id is None
        else db.query(Worker)
        .filter(Worker.id == payload.worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Forbidden.")

    weather = get_latest_site_weather(db, worker.site_id)
    temp = weather.temperature_c if weather else 0.0

    if payload.log_type in ("warming_break", "hydration_break"):
        worker.current_exposure_min = max(0, worker.current_exposure_min - payload.duration_minutes * 2)
        if payload.log_type == "warming_break" and payload.duration_minutes >= worker.min_rest_minutes:
            worker.current_exposure_min = 0
    else:
        worker.current_exposure_min += payload.duration_minutes

    log = ExposureLog(
        worker_id=worker.id,
        site_id=worker.site_id,
        log_type=payload.log_type,
        duration_minutes=payload.duration_minutes,
        ambient_temp_c=temp,
        notes=payload.notes,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(log)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action=f"EXPOSURE_{payload.log_type.upper()}",
        resource_type="worker",
        resource_id=worker.id,
        details={"duration_minutes": payload.duration_minutes, "new_exposure_min": worker.current_exposure_min},
    )
    db.commit()
    return {
        "worker_id": worker.id,
        "log_type": payload.log_type,
        "current_exposure_min": worker.current_exposure_min,
        "max_continuous_exposure_min": worker.max_continuous_exposure_min,
    }
