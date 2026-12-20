from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.models.domain import Alert, Incident, Notification, User, Worker
from app.schemas.domain import (
    AlertOut,
    AlertRespondRequest,
    IncidentCreate,
    IncidentOut,
    IncidentUpdate,
    NotificationOut,
)
from app.services.audit_service import record_audit_log
from app.services.aws_service import aws_service

router = APIRouter(tags=["Incidents, Alerts & Notifications"])


@router.get("/incidents", response_model=List[IncidentOut])
def list_incidents(
    site_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Incident).filter(Incident.organization_id == current_user.organization_id)
    if site_id is not None:
        get_org_site(site_id, current_user, db)
        q = q.filter(Incident.site_id == site_id)
    return q.order_by(desc(Incident.created_at), desc(Incident.id)).all()


@router.post("/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(payload.site_id, current_user, db)
    worker_id = payload.worker_id
    if worker_id is None and current_user.worker_profile:
        worker_id = current_user.worker_profile.id

    inc = Incident(
        organization_id=site.organization_id,
        site_id=site.id,
        reported_by_user_id=current_user.id,
        worker_id=worker_id,
        incident_type=payload.incident_type,
        severity=payload.severity,
        title=payload.title,
        description=payload.description,
    )
    db.add(inc)
    db.flush()

    alert = Alert(
        organization_id=site.organization_id,
        site_id=site.id,
        target_role="manager",
        related_user_id=current_user.id,
        alert_type="incident",
        severity=payload.severity,
        title=f"Hazard / Incident: {payload.title}",
        message=f"[{site.name}] {payload.description}",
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
        action="INCIDENT_REPORTED",
        resource_type="incident",
        resource_id=inc.id,
        details={"type": payload.incident_type, "severity": payload.severity},
    )
    db.commit()
    db.refresh(inc)
    aws_service.publish_safety_alert(alert.title, alert.message, {"incident_id": inc.id})
    return inc


@router.patch("/incidents/{incident_id}", response_model=IncidentOut)
def update_incident_status(
    incident_id: int,
    payload: IncidentUpdate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    inc = (
        db.query(Incident)
        .filter(Incident.id == incident_id, Incident.organization_id == current_user.organization_id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    inc.status = payload.status
    if payload.manager_response is not None:
        inc.manager_response = payload.manager_response.strip()
    if payload.status == "resolved":
        inc.resolved_at = datetime.now(timezone.utc)

    # Notify reporting worker when manager updates or responds to an incident
    recipient_user_id = inc.reported_by_user_id
    if not recipient_user_id and inc.worker_id:
        w = db.query(Worker).filter(Worker.id == inc.worker_id).first()
        recipient_user_id = w.user_id if w else None
    if recipient_user_id and recipient_user_id != current_user.id:
        reply_text = inc.manager_response or f"Status updated to {payload.status.replace('_', ' ')}."
        db.add(
            Alert(
                organization_id=inc.organization_id,
                site_id=inc.site_id,
                target_role="worker",
                target_user_id=recipient_user_id,
                related_user_id=current_user.id,
                alert_type="manager_reply",
                severity="moderate" if payload.status == "resolved" else "high",
                title=f"Update on '{inc.title}' ({payload.status.title()})",
                message=f"{current_user.full_name}: {reply_text}",
                manager_response=reply_text,
                responded_at=datetime.now(timezone.utc),
            )
        )
        db.add(
            Notification(
                user_id=recipient_user_id,
                channel="in_app",
                title=f"Manager update: {inc.title}",
                body=f"{current_user.full_name}: {reply_text}",
            )
        )

    record_audit_log(
        db=db,
        organization_id=inc.organization_id,
        actor_user_id=current_user.id,
        action="INCIDENT_UPDATED",
        resource_type="incident",
        resource_id=inc.id,
        details={"status": payload.status, "manager_response": inc.manager_response},
    )
    db.commit()
    db.refresh(inc)
    return inc


@router.get("/alerts", response_model=List[AlertOut])
def list_alerts(
    site_id: Optional[int] = None,
    include_cleared: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Alert).filter(Alert.organization_id == current_user.organization_id)
    if site_id is not None:
        get_org_site(site_id, current_user, db)
        q = q.filter(Alert.site_id == site_id)
    if not include_cleared:
        q = q.filter(Alert.is_cleared.is_(False))
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker":
        q = q.filter(
            (Alert.target_user_id == current_user.id)
            | ((Alert.target_role == "worker") & (Alert.target_user_id.is_(None)))
        )
    return q.order_by(desc(Alert.created_at), desc(Alert.id)).limit(60).all()


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(Alert)
        .filter(Alert.id == alert_id, Alert.organization_id == current_user.organization_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_acknowledged = True
    alert.acknowledged_by_user_id = current_user.id
    db.commit()
    return {"acknowledged": True, "alert_id": alert.id}


@router.post("/alerts/{alert_id}/respond", response_model=AlertOut)
def respond_to_alert(
    alert_id: int,
    payload: AlertRespondRequest,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(Alert)
        .filter(Alert.id == alert_id, Alert.organization_id == current_user.organization_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    now = datetime.now(timezone.utc)
    reply = payload.response.strip()
    alert.manager_response = reply
    alert.responded_at = now
    if payload.acknowledge:
        alert.is_acknowledged = True
        alert.acknowledged_by_user_id = current_user.id

    # Send reply straight back to the worker who initiated the request
    if alert.related_user_id and alert.related_user_id != current_user.id:
        db.add(
            Alert(
                organization_id=alert.organization_id,
                site_id=alert.site_id,
                target_role="worker",
                target_user_id=alert.related_user_id,
                related_user_id=current_user.id,
                alert_type="manager_reply",
                severity="moderate",
                title=f"Reply from {current_user.full_name}",
                message=reply,
                manager_response=reply,
                responded_at=now,
            )
        )
        db.add(
            Notification(
                user_id=alert.related_user_id,
                channel="in_app",
                title=f"Reply from {current_user.full_name}",
                body=reply,
            )
        )

    record_audit_log(
        db=db,
        organization_id=alert.organization_id,
        actor_user_id=current_user.id,
        action="ALERT_RESPONDED",
        resource_type="alert",
        resource_id=alert.id,
        details={"response": reply},
    )
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/alerts/{alert_id}/clear")
def clear_alert(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(Alert)
        .filter(Alert.id == alert_id, Alert.organization_id == current_user.organization_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Message not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and alert.target_user_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Cannot clear another user's message.")
    alert.is_acknowledged = True
    alert.is_cleared = True
    alert.cleared_at = datetime.now(timezone.utc)
    db.commit()
    return {"cleared": True, "alert_id": alert.id}


@router.post("/alerts/clear-old")
def clear_old_messages(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    role_name = current_user.role.name if current_user.role else "worker"
    alert_q = db.query(Alert).filter(
        Alert.organization_id == current_user.organization_id,
        Alert.is_cleared.is_(False),
        Alert.is_acknowledged.is_(True),
    )
    if role_name == "worker":
        alert_q = alert_q.filter(
            (Alert.target_user_id == current_user.id)
            | ((Alert.target_role == "worker") & (Alert.target_user_id.is_(None)))
        )
    cleared_alerts = alert_q.update({"is_cleared": True, "cleared_at": now}, synchronize_session=False)

    notif_q = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_cleared.is_(False),
    )
    cleared_notifs = notif_q.update({"is_read": True, "is_cleared": True, "cleared_at": now}, synchronize_session=False)
    db.commit()
    return {"cleared_alerts": cleared_alerts, "cleared_notifications": cleared_notifs}


@router.post("/alerts/supervisor-assistance")
def request_supervisor_assistance(
    site_id: Optional[int] = None,
    note: str = "Worker requested immediate on-site check.",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = current_user.worker_profile
    target_site_id = site_id or (worker.site_id if worker else None)
    if not target_site_id:
        raise HTTPException(status_code=400, detail="Site context required.")
    site = get_org_site(target_site_id, current_user, db)

    alert = Alert(
        organization_id=site.organization_id,
        site_id=site.id,
        target_role="manager",
        related_user_id=current_user.id,
        alert_type="assistance",
        severity="critical",
        title=f"Assistance Request — {current_user.full_name}",
        message=f"[{site.name}] {current_user.full_name}: {note}",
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
        action="SUPERVISOR_ASSISTANCE_REQUESTED",
        resource_type="site",
        resource_id=site.id,
        details={"note": note},
    )
    db.commit()
    aws_service.publish_safety_alert(alert.title, alert.message, {"site_id": site.id})
    return {"status": "sent", "alert_id": alert.id}


@router.get("/notifications", response_model=List[NotificationOut])
def list_my_notifications(
    include_cleared: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Notification).filter(Notification.user_id == current_user.id)
    if not include_cleared:
        q = q.filter(Notification.is_cleared.is_(False))
    return q.order_by(desc(Notification.created_at), desc(Notification.id)).limit(40).all()


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"read": True, "notification_id": notif.id}


@router.post("/notifications/{notification_id}/clear")
def clear_notification(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Message not found.")
    notif.is_read = True
    notif.is_cleared = True
    notif.cleared_at = datetime.now(timezone.utc)
    db.commit()
    return {"cleared": True, "notification_id": notif.id}
