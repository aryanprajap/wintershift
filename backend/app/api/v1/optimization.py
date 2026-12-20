from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.engines.optimization.cpsat_solver import run_workforce_optimization
from app.engines.safety.rules import validate_schedule_before_approval
from app.models.domain import Alert, Notification, Schedule, ScheduleAssignment, Site, Task, User, WeatherRecord, Worker
from app.schemas.domain import OptimizationRunRequest, ScheduleActionRequest, ScheduleAssignmentOut, ScheduleOut
from app.services.audit_service import record_audit_log
from app.services.weather_service import get_latest_site_weather, sync_live_weather_for_site

router = APIRouter(tags=["Workforce Optimization & Schedules"])


@router.post("/optimization/site/{site_id}/run", response_model=ScheduleOut)
async def optimize_site_schedule(
    site_id: int,
    payload: OptimizationRunRequest,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    if not weather:
        weather = await sync_live_weather_for_site(db, site)

    forecasts = (
        db.query(WeatherRecord)
        .filter(WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(True))
        .order_by(WeatherRecord.forecast_horizon_hr)
        .all()
    )
    workers = (
        db.query(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.availability))
        .filter(Worker.site_id == site.id, Worker.is_active.is_(True))
        .all()
    )
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}

    # Preserve previous approved task hours for schedule stability bonus
    prev_sched = (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.site_id == site.id, Schedule.status == "approved")
        .order_by(desc(Schedule.approved_at))
        .first()
    )
    prev_hours = {}
    if prev_sched:
        for a in prev_sched.assignments:
            if a.assignment_type == "task" and a.task_id:
                prev_hours[a.task_id] = a.start_hour

    res = run_workforce_optimization(
        workers=workers,
        tasks=tasks,
        current_weather=weather,
        forecasts=forecasts,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        shift_start_hour=payload.shift_start_hour,
        shift_end_hour=payload.shift_end_hour,
        timeout_seconds=payload.timeout_seconds,
        day_of_week=datetime.now(timezone.utc).weekday(),
        previous_task_hours=prev_hours,
    )

    schedule = Schedule(
        organization_id=site.organization_id,
        site_id=site.id,
        created_by_user_id=current_user.id,
        solver_status=res["solver_status"],
        status=res["status"],
        baseline_avg_risk=res["baseline_avg_risk"],
        optimized_avg_risk=res["optimized_avg_risk"],
        risk_reduction_pct=res["risk_reduction_pct"],
        utilization_pct=res["utilization_pct"],
        explanation_summary=res["explanation_summary"],
        diagnostics_json=res["diagnostics"],
    )
    db.add(schedule)
    db.flush()

    for item in res["assignments"]:
        db.add(
            ScheduleAssignment(
                schedule_id=schedule.id,
                worker_id=item["worker_id"],
                task_id=item["task_id"],
                assignment_type=item["assignment_type"],
                start_hour=item["start_hour"],
                end_hour=item["end_hour"],
                risk_score_at_assignment=item["risk_score_at_assignment"],
                notes=item["notes"],
            )
        )

    record_audit_log(
        db=db,
        organization_id=site.organization_id,
        actor_user_id=current_user.id,
        action="OPTIMIZATION_EXECUTED",
        resource_type="schedule",
        resource_id=schedule.id,
        details={
            "solver_status": res["solver_status"],
            "risk_reduction_pct": res["risk_reduction_pct"],
        },
    )
    db.commit()
    return (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.id == schedule.id)
        .first()
    )


@router.get("/schedules/site/{site_id}", response_model=List[ScheduleOut])
def list_site_schedules(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    return (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.site_id == site.id)
        .order_by(desc(Schedule.created_at), desc(Schedule.id))
        .limit(15)
        .all()
    )


@router.get("/schedules/worker/me")
def get_my_worker_schedule(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = current_user.worker_profile
    if not worker:
        raise HTTPException(status_code=404, detail="No worker profile linked to account.")

    site = db.query(Site).filter(Site.id == worker.site_id).first()
    org_users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.organization_id == current_user.organization_id, User.is_active.is_(True))
        .order_by(User.id)
        .all()
    )
    mgr_name = next((u.full_name for u in org_users if u.role and u.role.name in ("manager", "admin")), None)
    sup_name = next((u.full_name for u in org_users if u.role and u.role.name == "supervisor"), None)

    schedule = (
        db.query(Schedule)
        .filter(Schedule.site_id == worker.site_id, Schedule.status == "approved")
        .order_by(desc(Schedule.approved_at), desc(Schedule.id))
        .first()
    )
    if not schedule:
        schedule = (
            db.query(Schedule)
            .filter(Schedule.site_id == worker.site_id, Schedule.status == "draft")
            .order_by(desc(Schedule.created_at), desc(Schedule.id))
            .first()
        )
    if not schedule:
        return {
            "schedule_id": None,
            "schedule_status": "none",
            "site_name": site.name if site else "",
            "manager_name": mgr_name,
            "supervisor_name": sup_name,
            "assignments": [],
        }

    rows = (
        db.query(ScheduleAssignment)
        .filter(ScheduleAssignment.schedule_id == schedule.id, ScheduleAssignment.worker_id == worker.id)
        .order_by(ScheduleAssignment.start_hour)
        .all()
    )
    enriched = []
    for r in rows:
        task_obj = db.query(Task).options(joinedload(Task.requirements)).filter(Task.id == r.task_id).first() if r.task_id else None
        enriched.append(
            {
                **ScheduleAssignmentOut.model_validate(r).model_dump(),
                "task_title": task_obj.title if task_obj else "Warming & Hydration Break",
                "task_description": task_obj.description if task_obj else r.notes,
                "required_ppe": task_obj.requirements.required_ppe_json if task_obj and task_obj.requirements else [],
                "is_safety_restricted": task_obj.is_safety_restricted if task_obj else False,
            }
        )
    return {
        "schedule_id": schedule.id,
        "schedule_status": schedule.status,
        "solver_status": schedule.solver_status,
        "site_name": site.name if site else "",
        "manager_name": mgr_name,
        "supervisor_name": sup_name,
        "assignments": enriched,
    }


@router.get("/schedules/{schedule_id}", response_model=ScheduleOut)
def get_schedule(
    schedule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sched = (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.id == schedule_id, Schedule.organization_id == current_user.organization_id)
        .first()
    )
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    return sched


@router.post("/schedules/{schedule_id}/approve", response_model=ScheduleOut)
def approve_schedule(
    schedule_id: int,
    payload: ScheduleActionRequest | None = None,
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    sched = (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.id == schedule_id, Schedule.organization_id == current_user.organization_id)
        .first()
    )
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    site = get_org_site(sched.site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id).all()
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}

    if weather:
        errors = validate_schedule_before_approval(
            schedule=sched,
            site=site,
            weather=weather,
            workers=workers,
            tasks=tasks,
            industry_type=site.industry_type,
            org_overrides=org_cfg,
        )
        if errors:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Safety revalidation blocked schedule approval: {' | '.join(errors)}",
            )

    # Supersede older approved schedules on same site
    db.query(Schedule).filter(
        Schedule.site_id == site.id, Schedule.status == "approved", Schedule.id != sched.id
    ).update({"status": "superseded"})

    sched.status = "approved"
    sched.approved_by_user_id = current_user.id
    sched.approved_at = datetime.now(timezone.utc)
    approve_note = (payload.reason if payload and payload.reason else "").strip()
    db.add(
        Alert(
            organization_id=site.organization_id,
            site_id=site.id,
            target_role="worker",
            related_user_id=current_user.id,
            alert_type="schedule",
            severity="moderate",
            title=f"Shift Schedule Approved — {site.name}",
            message=f"{current_user.full_name} approved today's updated shift plan." + (f" Note: {approve_note}" if approve_note else " Check your Tasks tab for your time window."),
            manager_response=approve_note,
            responded_at=datetime.now(timezone.utc),
        )
    )
    for w in workers:
        if w.user_id:
            db.add(
                Notification(
                    user_id=w.user_id,
                    channel="in_app",
                    title="Today's shift schedule is ready",
                    body=f"Approved by {current_user.full_name}." + (f" {approve_note}" if approve_note else " Open Tasks to confirm your time window."),
                )
            )
    record_audit_log(
        db=db,
        organization_id=site.organization_id,
        actor_user_id=current_user.id,
        action="SCHEDULE_APPROVED",
        resource_type="schedule",
        resource_id=sched.id,
        details={"reason": payload.reason if payload else ""},
    )
    db.commit()
    db.refresh(sched)
    return sched


@router.post("/schedules/{schedule_id}/reject", response_model=ScheduleOut)
def reject_schedule(
    schedule_id: int,
    payload: ScheduleActionRequest | None = None,
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    sched = (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.id == schedule_id, Schedule.organization_id == current_user.organization_id)
        .first()
    )
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    sched.status = "rejected"
    record_audit_log(
        db=db,
        organization_id=sched.organization_id,
        actor_user_id=current_user.id,
        action="SCHEDULE_REJECTED",
        resource_type="schedule",
        resource_id=sched.id,
        details={"reason": payload.reason if payload else "Manager rejected"},
    )
    db.commit()
    db.refresh(sched)
    return sched


@router.post("/schedules/assignments/{assignment_id}/acknowledge")
def acknowledge_assignment(
    assignment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = db.query(ScheduleAssignment).filter(ScheduleAssignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if current_user.worker_profile and assignment.worker_id != current_user.worker_profile.id:
        raise HTTPException(status_code=403, detail="Cannot acknowledge another worker's assignment.")
    assignment.acknowledged_by_worker = True
    assignment.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"acknowledged": True, "assignment_id": assignment.id}
