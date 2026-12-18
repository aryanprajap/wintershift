from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site
from app.db.session import get_db
from app.engines.protection.engine import clear_protection_event, evaluate_and_apply_protection
from app.models.domain import ProtectionEvent, Task, User, Worker
from app.schemas.domain import ProtectionClearRequest, ProtectionEventOut
from app.services.weather_service import get_latest_site_weather, sync_live_weather_for_site

router = APIRouter(prefix="/protection", tags=["Protection Mode"])


@router.get("/site/{site_id}", response_model=List[ProtectionEventOut])
def list_protection_events(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    return (
        db.query(ProtectionEvent)
        .filter(ProtectionEvent.site_id == site.id)
        .order_by(desc(ProtectionEvent.activated_at), desc(ProtectionEvent.id))
        .all()
    )


@router.post("/site/{site_id}/evaluate")
async def evaluate_site_protection(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    if not weather:
        weather = await sync_live_weather_for_site(db, site)

    workers = (
        db.query(Worker)
        .options(joinedload(Worker.skills))
        .filter(Worker.site_id == site.id, Worker.is_active.is_(True))
        .all()
    )
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}

    return evaluate_and_apply_protection(
        db=db,
        site=site,
        weather=weather,
        workers=workers,
        tasks=tasks,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        actor_user_id=current_user.id,
    )


@router.post("/events/{event_id}/clear", response_model=ProtectionEventOut)
async def clear_protection(
    event_id: int,
    payload: ProtectionClearRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = (
        db.query(ProtectionEvent)
        .filter(
            ProtectionEvent.id == event_id,
            ProtectionEvent.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not event:
        raise HTTPException(status_code=404, detail="Protection event not found.")

    site = get_org_site(event.site_id, current_user, db)
    weather = get_latest_site_weather(db, site.id)
    if not weather:
        weather = await sync_live_weather_for_site(db, site)
    workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id).all()
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}

    return clear_protection_event(
        db=db,
        event=event,
        actor=current_user,
        site=site,
        weather=weather,
        workers=workers,
        tasks=tasks,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        clearance_notes=payload.clearance_notes,
    )
