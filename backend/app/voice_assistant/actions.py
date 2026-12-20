from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.engines.optimization.cpsat_solver import run_workforce_optimization
from app.engines.protection.engine import evaluate_and_apply_protection
from app.models.domain import (
    Alert,
    ExposureLog,
    Incident,
    Notification,
    PPERecord,
    Schedule,
    ScheduleAssignment,
    Site,
    Task,
    User,
    VoicePendingAction,
    WeatherRecord,
    Worker,
    WorkerAvailability,
    WorkerSkill,
)
from app.services.audit_service import record_audit_log
from app.services.aws_service import aws_service
from app.services.weather_service import get_latest_site_weather

MANAGER_ONLY_ACTIONS = {
    "create_worker",
    "send_worker_message",
    "update_worker_status",
    "respond_to_alert",
    "run_safety_check",
    "generate_schedule",
    "create_incident",
}

WORKER_ALLOWED_ACTIONS = {
    "request_help",
    "log_break",
    "report_missing_ppe",
    "report_hazard",
}


def _resolve_site(db: Session, org_id: int, raw_site_id: Any, fallback_site_id: Optional[int]) -> Optional[Site]:
    """Safely resolve a Site from an integer ID, numeric string, site name, or fallback site_id."""
    if isinstance(raw_site_id, int):
        s = db.query(Site).filter(Site.id == raw_site_id, Site.organization_id == org_id).first()
        if s:
            return s
    elif isinstance(raw_site_id, str) and raw_site_id.strip():
        val = raw_site_id.strip()
        if val.isdigit():
            s = db.query(Site).filter(Site.id == int(val), Site.organization_id == org_id).first()
            if s:
                return s
        else:
            s = db.query(Site).filter(Site.organization_id == org_id, Site.name.ilike(f"%{val}%")).first()
            if s:
                return s
    if fallback_site_id is not None:
        return db.query(Site).filter(Site.id == fallback_site_id, Site.organization_id == org_id).first()
    return db.query(Site).filter(Site.organization_id == org_id, Site.is_active.is_(True)).first()


def _resolve_worker(db: Session, org_id: int, raw_worker: Any) -> Optional[Worker]:
    """Safely resolve a Worker from an integer ID, numeric string, or worker name."""
    if isinstance(raw_worker, int):
        return db.query(Worker).filter(Worker.id == raw_worker, Worker.organization_id == org_id).first()
    if isinstance(raw_worker, str) and raw_worker.strip():
        val = raw_worker.strip()
        if val.isdigit():
            return db.query(Worker).filter(Worker.id == int(val), Worker.organization_id == org_id).first()
        return db.query(Worker).filter(Worker.organization_id == org_id, Worker.full_name.ilike(f"%{val}%")).first()
    return None


def _next_employee_code(db: Session, org_id: int) -> str:
    existing = db.query(Worker.employee_code).filter(Worker.organization_id == org_id).all()
    nums = []
    for (code,) in existing:
        m = re.search(r"(\d+)$", code or "")
        if m:
            nums.append(int(m.group(1)))
    next_num = (max(nums) + 1) if nums else 101
    return f"FQ-{next_num}"


def create_pending_action(
    db: Session,
    user: User,
    site_id: Optional[int],
    copilot_role: str,
    action_type: str,
    summary: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    # Cancel any older pending action for this user in the same role to keep conversation crisp
    db.query(VoicePendingAction).filter(
        VoicePendingAction.user_id == user.id,
        VoicePendingAction.copilot_role == copilot_role,
        VoicePendingAction.status == "pending",
    ).update({"status": "cancelled", "resolved_at": datetime.now(timezone.utc)}, synchronize_session=False)

    action_id = uuid.uuid4().hex
    rec = VoicePendingAction(
        id=action_id,
        organization_id=user.organization_id,
        site_id=site_id,
        user_id=user.id,
        copilot_role=copilot_role,
        action_type=action_type,
        summary=summary[:250],
        payload_json=payload,
        status="pending",
    )
    db.add(rec)
    db.flush()
    return {
        "id": rec.id,
        "action_type": rec.action_type,
        "summary": rec.summary,
        "payload": rec.payload_json,
        "status": rec.status,
    }


def get_latest_pending_action(db: Session, user: User, copilot_role: str, action_id: Optional[str] = None) -> Optional[VoicePendingAction]:
    q = db.query(VoicePendingAction).filter(
        VoicePendingAction.user_id == user.id,
        VoicePendingAction.organization_id == user.organization_id,
        VoicePendingAction.copilot_role == copilot_role,
        VoicePendingAction.status == "pending",
    )
    if action_id:
        q = q.filter(VoicePendingAction.id == action_id)
    return q.order_by(desc(VoicePendingAction.created_at)).first()


def cancel_pending_action(db: Session, user: User, action_id: str) -> Dict[str, Any]:
    rec = (
        db.query(VoicePendingAction)
        .filter(
            VoicePendingAction.id == action_id,
            VoicePendingAction.organization_id == user.organization_id,
            VoicePendingAction.user_id == user.id,
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Pending action not found.")
    if rec.status != "pending":
        return {"id": rec.id, "status": rec.status, "summary": rec.summary}
    rec.status = "cancelled"
    rec.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": rec.id, "status": "cancelled", "summary": rec.summary}


def execute_pending_action(db: Session, user: User, action_id: str) -> Dict[str, Any]:
    rec = (
        db.query(VoicePendingAction)
        .filter(
            VoicePendingAction.id == action_id,
            VoicePendingAction.organization_id == user.organization_id,
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Pending action not found.")

    role_name = user.role.name if user.role else "worker"
    if rec.action_type in MANAGER_ONLY_ACTIONS and role_name not in ("admin", "manager", "supervisor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers or supervisors can confirm this action.",
        )
    if rec.user_id != user.id and role_name not in ("admin", "manager"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot confirm another user's action.")

    if rec.status == "executed":
        return {"id": rec.id, "status": "executed", "summary": rec.summary, **(rec.result_json or {})}
    if rec.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This action was already cancelled.")

    payload = rec.payload_json or {}
    now = datetime.now(timezone.utc)
    result: Dict[str, Any] = {"action_type": rec.action_type}

    if rec.action_type == "create_worker":
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), rec.site_id)
        if not site:
            raise HTTPException(status_code=400, detail="Target site not found.")
        code = payload.get("employee_code") or _next_employee_code(db, user.organization_id)
        if db.query(Worker).filter(Worker.organization_id == user.organization_id, Worker.employee_code == code).first():
            code = f"{code}-{uuid.uuid4().hex[:3].upper()}"
        full_name = str(payload.get("full_name", "")).strip()
        if not full_name:
            raise HTTPException(status_code=400, detail="Worker name is required.")
        skill_name = str(payload.get("skill_name") or "general_winter_ops").strip().lower().replace(" ", "_")
        tol = str(payload.get("cold_tolerance_level") or "standard").lower()
        if tol not in ("low", "standard", "high"):
            tol = "standard"
        max_exp = 70 if tol == "high" else (45 if tol == "low" else 60)

        worker = Worker(
            organization_id=user.organization_id,
            site_id=site.id,
            employee_code=code,
            full_name=full_name,
            role_title=str(payload.get("role_title") or "Field Technician").strip(),
            cold_tolerance_level=tol,
            max_shift_hours=8.0,
            max_continuous_exposure_min=max_exp,
            min_rest_minutes=15,
            ppe_compliance_status="pending",
            is_available_today=True,
        )
        db.add(worker)
        db.flush()
        db.add(WorkerSkill(worker_id=worker.id, skill_name=skill_name, certification_code=f"CERT-{code}", verified=True))
        for dow in range(7):
            db.add(WorkerAvailability(worker_id=worker.id, day_of_week=dow, start_hour=7, end_hour=17, is_available=(dow < 6)))
        record_audit_log(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="VOICE_WORKER_CREATED",
            resource_type="worker",
            resource_id=worker.id,
            details={"full_name": full_name, "skill": skill_name, "employee_code": code, "tolerance": tol},
        )
        result.update({
            "message": f"Added {full_name} ({code}) to {site.name} with {skill_name.replace('_', ' ')} skill.",
            "worker_id": worker.id,
            "employee_code": code,
        })

    elif rec.action_type == "send_worker_message":
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), rec.site_id)
        if not site:
            raise HTTPException(status_code=400, detail="Target site not found.")
        text_msg = str(payload.get("message") or "").strip()
        if not text_msg:
            raise HTTPException(status_code=400, detail="Message text cannot be empty.")
        broadcast = bool(payload.get("broadcast", False))
        target_user_id: Optional[int] = None
        recipient_label = f"all workers at {site.name}"
        if not broadcast and payload.get("worker_id") is not None:
            w = _resolve_worker(db, user.organization_id, payload.get("worker_id"))
            if w:
                target_user_id = w.user_id
                recipient_label = w.full_name

        alert = Alert(
            organization_id=user.organization_id,
            site_id=site.id,
            target_role="worker",
            target_user_id=target_user_id,
            related_user_id=user.id,
            alert_type="manager_reply",
            severity=str(payload.get("severity") or "moderate"),
            title=str(payload.get("title") or f"Message from {user.full_name}"),
            message=text_msg,
            manager_response=text_msg,
            responded_at=now,
        )
        db.add(alert)
        if broadcast:
            crew = db.query(Worker).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
            for cw in crew:
                if cw.user_id:
                    db.add(Notification(user_id=cw.user_id, channel="in_app", title=alert.title, body=text_msg))
        elif target_user_id:
            db.add(Notification(user_id=target_user_id, channel="in_app", title=alert.title, body=text_msg))
        record_audit_log(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="VOICE_MESSAGE_SENT",
            resource_type="alert",
            resource_id=alert.id if alert.id else site.id,
            details={"recipient": recipient_label, "broadcast": broadcast, "message": text_msg},
        )
        result.update({
            "message": f"Sent message to {recipient_label}.",
            "recipient": recipient_label,
        })

    elif rec.action_type == "update_worker_status":
        w = _resolve_worker(db, user.organization_id, payload.get("worker_id"))
        if not w:
            raise HTTPException(status_code=404, detail="Worker not found.")
        changes: List[str] = []
        if "is_available_today" in payload and payload["is_available_today"] is not None:
            w.is_available_today = bool(payload["is_available_today"])
            changes.append("available today" if w.is_available_today else "off today")
        if "ppe_compliance_status" in payload and payload["ppe_compliance_status"] in ("verified", "missing_ppe", "pending"):
            w.ppe_compliance_status = payload["ppe_compliance_status"]
            changes.append(f"gear {w.ppe_compliance_status.replace('_', ' ')}")
            if w.ppe_compliance_status == "verified":
                w.protection_restricted = False
                db.add(
                    PPERecord(
                        worker_id=w.id,
                        site_id=w.site_id,
                        checklist_json={
                            "insulated_thermal_jacket": True,
                            "cold_weather_gloves": True,
                            "slip_resistant_winter_boots": True,
                            "high_vis_vest": True,
                            "hard_hat_with_liner": True,
                        },
                        all_required_present=True,
                        missing_items_json=[],
                        verified_by_user_id=user.id,
                    )
                )
        if w.user_id and changes:
            db.add(
                Notification(
                    user_id=w.user_id,
                    channel="in_app",
                    title=f"Status updated by {user.full_name}",
                    body=f"Your profile was updated: {', '.join(changes)}.",
                )
            )
        record_audit_log(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="VOICE_WORKER_UPDATED",
            resource_type="worker",
            resource_id=w.id,
            details={"changes": changes},
        )
        result.update({"message": f"Updated {w.full_name}: {', '.join(changes)}.", "worker_id": w.id})

    elif rec.action_type == "respond_to_alert":
        alert = (
            db.query(Alert)
            .filter(Alert.id == payload.get("alert_id"), Alert.organization_id == user.organization_id)
            .first()
        )
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found.")
        reply = str(payload.get("response") or "On the way.").strip()
        alert.manager_response = reply
        alert.responded_at = now
        alert.is_acknowledged = True
        alert.acknowledged_by_user_id = user.id
        if alert.related_user_id and alert.related_user_id != user.id:
            db.add(
                Alert(
                    organization_id=alert.organization_id,
                    site_id=alert.site_id,
                    target_role="worker",
                    target_user_id=alert.related_user_id,
                    related_user_id=user.id,
                    alert_type="manager_reply",
                    severity="moderate",
                    title=f"Reply from {user.full_name}",
                    message=reply,
                    manager_response=reply,
                    responded_at=now,
                )
            )
            db.add(Notification(user_id=alert.related_user_id, channel="in_app", title=f"Reply from {user.full_name}", body=reply))
        record_audit_log(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="VOICE_ALERT_RESPONDED",
            resource_type="alert",
            resource_id=alert.id,
            details={"response": reply},
        )
        result.update({"message": f"Replied to '{alert.title}': {reply}", "alert_id": alert.id})

    elif rec.action_type == "run_safety_check":
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), rec.site_id)
        if not site:
            raise HTTPException(status_code=404, detail="Site not found.")
        weather = get_latest_site_weather(db, site.id)
        if not weather:
            raise HTTPException(status_code=400, detail="Sync weather before running a safety check.")
        workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
        tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
        org_cfg = user.organization.risk_config_json if user.organization else {}
        ev = evaluate_and_apply_protection(db, site, weather, workers, tasks, site.industry_type, org_cfg, user.id)
        result.update({
            "message": f"Safety check complete for {site.name}. Hold active: {'Yes' if ev['protection_mode_active'] else 'No'}.",
            "protection_mode_active": ev["protection_mode_active"],
        })

    elif rec.action_type == "generate_schedule":
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), rec.site_id)
        if not site:
            raise HTTPException(status_code=404, detail="Site not found.")
        weather = get_latest_site_weather(db, site.id)
        if not weather:
            raise HTTPException(status_code=400, detail="Sync weather first.")
        forecasts = db.query(WeatherRecord).filter(WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(True)).all()
        workers = db.query(Worker).options(joinedload(Worker.skills), joinedload(Worker.availability)).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
        tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
        org_cfg = user.organization.risk_config_json if user.organization else {}
        opt = run_workforce_optimization(workers, tasks, weather, forecasts, site.industry_type, org_cfg)
        sched = Schedule(
            organization_id=site.organization_id,
            site_id=site.id,
            created_by_user_id=user.id,
            solver_status=opt["solver_status"],
            status=opt["status"],
            baseline_avg_risk=opt["baseline_avg_risk"],
            optimized_avg_risk=opt["optimized_avg_risk"],
            risk_reduction_pct=opt["risk_reduction_pct"],
            utilization_pct=opt["utilization_pct"],
            explanation_summary=opt["explanation_summary"],
            diagnostics_json=opt["diagnostics"],
        )
        db.add(sched)
        db.flush()
        for item in opt["assignments"]:
            db.add(ScheduleAssignment(schedule_id=sched.id, **item))
        record_audit_log(
            db=db,
            organization_id=site.organization_id,
            actor_user_id=user.id,
            action="VOICE_SCHEDULE_GENERATED",
            resource_type="schedule",
            resource_id=sched.id,
            details={"solver_status": opt["solver_status"], "risk_reduction_pct": opt["risk_reduction_pct"]},
        )
        result.update({"message": opt["explanation_summary"], "schedule_id": sched.id})

    elif rec.action_type == "create_incident":
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), rec.site_id)
        if not site:
            raise HTTPException(status_code=404, detail="Site not found.")
        inc = Incident(
            organization_id=site.organization_id,
            site_id=site.id,
            reported_by_user_id=user.id,
            worker_id=user.worker_profile.id if user.worker_profile else None,
            incident_type=payload.get("incident_type") or "hazard",
            severity=payload.get("severity") or "high",
            title=str(payload.get("title") or "Site hazard reported")[:180],
            description=str(payload.get("description") or payload.get("title") or "Reported via voice assistant"),
        )
        db.add(inc)
        db.flush()
        record_audit_log(
            db=db,
            organization_id=site.organization_id,
            actor_user_id=user.id,
            action="VOICE_INCIDENT_CREATED",
            resource_type="incident",
            resource_id=inc.id,
            details={"severity": inc.severity, "type": inc.incident_type},
        )
        result.update({"message": f"Incident logged: {inc.title}.", "incident_id": inc.id})

    # --- Worker Safe Personal Actions ---
    elif rec.action_type == "request_help":
        worker = user.worker_profile
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), worker.site_id if worker else rec.site_id)
        if not site:
            raise HTTPException(status_code=400, detail="Site not found.")
        note = str(payload.get("note") or "Need assistance on site.").strip()
        alert = Alert(
            organization_id=site.organization_id,
            site_id=site.id,
            target_role="manager",
            related_user_id=user.id,
            alert_type="assistance",
            severity="critical",
            title=f"Assistance Request — {user.full_name}",
            message=f"[{site.name}] {user.full_name}: {note}",
        )
        db.add(alert)
        managers = db.query(User).filter(User.organization_id == site.organization_id, User.is_active.is_(True)).all()
        for mgr in managers:
            if mgr.role and mgr.role.name in ("admin", "manager", "supervisor"):
                db.add(Notification(user_id=mgr.id, channel="in_app", title=alert.title, body=alert.message))
        record_audit_log(
            db=db,
            organization_id=site.organization_id,
            actor_user_id=user.id,
            action="VOICE_HELP_REQUESTED",
            resource_type="site",
            resource_id=site.id,
            details={"note": note},
        )
        aws_service.publish_safety_alert(alert.title, alert.message, {"site_id": site.id})
        result.update({"message": "Help request sent! Your manager got an instant alert with sound."})

    elif rec.action_type == "log_break":
        worker = user.worker_profile
        if not worker:
            raise HTTPException(status_code=404, detail="Worker profile not found.")
        duration = max(5, min(60, int(payload.get("duration_minutes") or 15)))
        log_type = payload.get("log_type") if payload.get("log_type") in ("warming_break", "hydration_break") else "warming_break"
        weather = get_latest_site_weather(db, worker.site_id)
        worker.current_exposure_min = max(0, worker.current_exposure_min - duration * 2)
        if log_type == "warming_break" and duration >= worker.min_rest_minutes:
            worker.current_exposure_min = 0
        db.add(
            ExposureLog(
                worker_id=worker.id,
                site_id=worker.site_id,
                log_type=log_type,
                duration_minutes=duration,
                ambient_temp_c=weather.temperature_c if weather else 0.0,
                notes="Logged via FrostIQ Safety Assistant",
                recorded_at=now,
            )
        )
        record_audit_log(
            db=db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="VOICE_BREAK_LOGGED",
            resource_type="worker",
            resource_id=worker.id,
            details={"duration_minutes": duration, "log_type": log_type},
        )
        result.update({"message": f"Logged {duration}-minute {log_type.replace('_', ' ')}. Stay warm!"})

    elif rec.action_type == "report_missing_ppe":
        worker = user.worker_profile
        if not worker:
            raise HTTPException(status_code=404, detail="Worker profile not found.")
        site = db.query(Site).filter(Site.id == worker.site_id).first()
        items = payload.get("missing_items") or ["cold_weather_gloves"]
        worker.ppe_compliance_status = "missing_ppe"
        worker.protection_restricted = True
        db.add(
            PPERecord(
                worker_id=worker.id,
                site_id=worker.site_id,
                checklist_json={item: False for item in items},
                all_required_present=False,
                missing_items_json=items,
                verified_by_user_id=user.id,
            )
        )
        db.add(
            Alert(
                organization_id=worker.organization_id,
                site_id=worker.site_id,
                target_role="manager",
                related_user_id=user.id,
                alert_type="missing_ppe",
                severity="critical",
                title=f"Missing Gear — {worker.full_name}",
                message=f"[{site.name if site else ''}] {worker.full_name} reported missing: {', '.join(i.replace('_', ' ') for i in items)}.",
            )
        )
        record_audit_log(
            db=db,
            organization_id=worker.organization_id,
            actor_user_id=user.id,
            action="VOICE_MISSING_PPE_REPORTED",
            resource_type="worker",
            resource_id=worker.id,
            details={"missing_items": items},
        )
        result.update({"message": f"Reported missing {', '.join(i.replace('_', ' ') for i in items)}. Your manager was alerted."})

    elif rec.action_type == "report_hazard":
        worker = user.worker_profile
        site = _resolve_site(db, user.organization_id, payload.get("site_id"), worker.site_id if worker else rec.site_id)
        if not site:
            raise HTTPException(status_code=400, detail="Site not found.")
        inc = Incident(
            organization_id=site.organization_id,
            site_id=site.id,
            reported_by_user_id=user.id,
            worker_id=worker.id if worker else None,
            incident_type=payload.get("incident_type") or "hazard",
            severity=payload.get("severity") or "high",
            title=str(payload.get("title") or "Hazard reported")[:180],
            description=str(payload.get("description") or payload.get("title") or "Reported via assistant"),
        )
        db.add(inc)
        db.add(
            Alert(
                organization_id=site.organization_id,
                site_id=site.id,
                target_role="manager",
                related_user_id=user.id,
                alert_type="incident",
                severity=inc.severity,
                title=f"Hazard: {inc.title}",
                message=f"[{site.name}] {user.full_name}: {inc.description}",
            )
        )
        record_audit_log(
            db=db,
            organization_id=site.organization_id,
            actor_user_id=user.id,
            action="VOICE_HAZARD_REPORTED",
            resource_type="incident",
            resource_id=inc.id if inc.id else site.id,
            details={"title": inc.title, "severity": inc.severity},
        )
        result.update({"message": f"Hazard reported to your manager: {inc.title}."})
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported action type: {rec.action_type}")

    rec.status = "executed"
    rec.result_json = result
    rec.resolved_at = now
    db.commit()
    return {"id": rec.id, "status": "executed", "summary": rec.summary, **result}
