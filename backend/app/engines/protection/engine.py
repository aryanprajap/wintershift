from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.engines.safety.rules import evaluate_site_safety_rules
from app.models.domain import Alert, Notification, ProtectionEvent, Site, Task, User, WeatherRecord, Worker
from app.services.audit_service import record_audit_log
from app.services.aws_service import aws_service


def evaluate_and_apply_protection(
    db: Session,
    site: Site,
    weather: WeatherRecord,
    workers: List[Worker],
    tasks: List[Task],
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]] = None,
    actor_user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Evaluate safety rules and automatically activate Protection Mode, task restrictions,
    worker restrictions, supervisor alerts, audit log, and AWS SNS/CloudWatch signals.
    """
    eval_result = evaluate_site_safety_rules(site, weather, workers, tasks, industry_type, org_overrides)
    restricted_task_ids = set(eval_result["restricted_task_ids"])
    restricted_worker_ids = set(eval_result["restricted_worker_ids"])

    for task in tasks:
        if task.id in restricted_task_ids:
            task.is_safety_restricted = True
            if task.status in ("pending", "scheduled"):
                task.status = "restricted"
        else:
            task.is_safety_restricted = False
            if task.status == "restricted":
                task.status = "pending"

    for worker in workers:
        worker.protection_restricted = worker.id in restricted_worker_ids

    created_events: List[ProtectionEvent] = []
    if eval_result["protection_required"]:
        site.protection_mode_active = eval_result["site_wide_critical"] or len(restricted_task_ids) > 0
        site.latest_risk_score = eval_result["site_risk"]["score"]
        site.latest_risk_band = eval_result["site_risk"]["risk_band"]

        active_events = (
            db.query(ProtectionEvent)
            .filter(ProtectionEvent.site_id == site.id, ProtectionEvent.status == "active")
            .all()
        )
        active_rules = {(e.rule_violated, e.worker_id) for e in active_events}

        for violation in eval_result["violations"]:
            rule_key = (violation["rule"], violation.get("worker_id"))
            if rule_key in active_rules:
                continue
            event = ProtectionEvent(
                organization_id=site.organization_id,
                site_id=site.id,
                worker_id=violation.get("worker_id"),
                trigger_type="automatic_safety_rule",
                severity=violation["severity"],
                rule_violated=violation["rule"],
                description=violation["message"],
                restricted_tasks_json=sorted(restricted_task_ids),
                status="active",
            )
            db.add(event)
            created_events.append(event)
            active_rules.add(rule_key)

            alert = Alert(
                organization_id=site.organization_id,
                site_id=site.id,
                target_role="manager",
                severity=violation["severity"],
                title=f"Protection Mode Alert: {violation['rule']}",
                message=f"[{site.name}] {violation['message']}",
            )
            db.add(alert)

            # Notify site managers/supervisors in app
            supervisors = (
                db.query(User)
                .filter(User.organization_id == site.organization_id, User.is_active.is_(True))
                .all()
            )
            for usr in supervisors:
                if usr.role and usr.role.name in ("admin", "manager", "supervisor"):
                    db.add(
                        Notification(
                            user_id=usr.id,
                            channel="in_app",
                            title=alert.title,
                            body=alert.message,
                        )
                    )

        if created_events:
            record_audit_log(
                db=db,
                organization_id=site.organization_id,
                actor_user_id=actor_user_id,
                action="PROTECTION_MODE_ACTIVATED",
                resource_type="site",
                resource_id=site.id,
                details={
                    "events_created": len(created_events),
                    "restricted_task_ids": sorted(restricted_task_ids),
                    "restricted_worker_ids": sorted(restricted_worker_ids),
                },
            )
            aws_service.publish_safety_alert(
                subject=f"FrostIQ Protection Mode: {site.name}",
                message=f"{len(created_events)} safety rule violation(s) activated Protection Mode.",
                metadata={"site_id": site.id, "site_risk": eval_result["site_risk"]["score"]},
            )
            aws_service.emit_telemetry(
                "protection_mode_triggered",
                {"site_id": site.id, "risk_score": eval_result["site_risk"]["score"], "count": len(created_events)},
            )
    else:
        site.latest_risk_score = eval_result["site_risk"]["score"]
        site.latest_risk_band = eval_result["site_risk"]["risk_band"]

    db.commit()
    return {
        "evaluation": eval_result,
        "new_events_count": len(created_events),
        "protection_mode_active": site.protection_mode_active,
    }


def clear_protection_event(
    db: Session,
    event: ProtectionEvent,
    actor: User,
    site: Site,
    weather: WeatherRecord,
    workers: List[Worker],
    tasks: List[Task],
    industry_type: str,
    org_overrides: Optional[Dict[str, Any]],
    clearance_notes: str,
) -> ProtectionEvent:
    """
    Authorized safety clearance workflow.
    Workers are forbidden from clearing events; managers/supervisors cannot clear an active
    hazard if the underlying deterministic rule violation is still present.
    """
    role_name = actor.role.name if actor.role else "worker"
    if role_name not in ("admin", "manager", "supervisor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized managers or safety supervisors may clear Protection Mode events.",
        )

    if event.status == "cleared":
        return event

    current_eval = evaluate_site_safety_rules(site, weather, workers, tasks, industry_type, org_overrides)
    still_violated = [
        v
        for v in current_eval["violations"]
        if v["rule"] == event.rule_violated and v.get("worker_id") == event.worker_id
    ]
    if still_violated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot clear '{event.rule_violated}' while hazard condition remains active: "
                f"{still_violated[0]['message']} Remediate weather/PPE/exposure condition and reassess first."
            ),
        )

    event.status = "cleared"
    event.cleared_at = datetime.now(timezone.utc)
    event.cleared_by_user_id = actor.id
    event.clearance_notes = clearance_notes

    remaining_active = (
        db.query(ProtectionEvent)
        .filter(
            ProtectionEvent.site_id == site.id,
            ProtectionEvent.status == "active",
            ProtectionEvent.id != event.id,
        )
        .count()
    )
    if remaining_active == 0:
        site.protection_mode_active = False

    # Notify affected worker(s) when a safety hold is cleared
    db.add(
        Alert(
            organization_id=site.organization_id,
            site_id=site.id,
            target_role="worker",
            related_user_id=actor.id,
            alert_type="manager_reply",
            severity="moderate",
            title=f"Safety Stop Cleared — {site.name}",
            message=f"{actor.full_name} cleared '{event.rule_violated}'. Note: {clearance_notes}",
            manager_response=clearance_notes,
            responded_at=datetime.now(timezone.utc),
        )
    )
    for w in workers:
        if w.user_id and (event.worker_id is None or w.id == event.worker_id):
            db.add(
                Notification(
                    user_id=w.user_id,
                    channel="in_app",
                    title="Safety stop cleared",
                    body=f"{actor.full_name} cleared the safety hold: {clearance_notes}",
                )
            )

    record_audit_log(
        db=db,
        organization_id=site.organization_id,
        actor_user_id=actor.id,
        action="PROTECTION_EVENT_CLEARED",
        resource_type="protection_event",
        resource_id=event.id,
        details={"rule_violated": event.rule_violated, "clearance_notes": clearance_notes},
    )
    db.commit()
    db.refresh(event)
    return event
