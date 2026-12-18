from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.engines.protection.engine import evaluate_and_apply_protection
from app.models.domain import Task, User, WeatherRecord, Worker
from app.schemas.domain import WeatherOut, WeatherSimulateRequest
from app.services.audit_service import record_audit_log
from app.services.weather_service import (
    inject_simulated_weather,
    is_weather_fresh,
    sync_live_weather_for_site,
)

router = APIRouter(prefix="/weather", tags=["Weather Intelligence"])


@router.get("/site/{site_id}")
async def get_site_weather(
    site_id: int,
    force_refresh: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    rec = await sync_live_weather_for_site(db, site, force=force_refresh)
    return {
        "weather": WeatherOut.model_validate(rec),
        "is_fresh": is_weather_fresh(rec),
        "data_source": rec.data_source,
        "provider": "open_meteo" if rec.data_source == "live" else rec.data_source,
    }


@router.get("/site/{site_id}/forecast", response_model=List[WeatherOut])
async def get_site_forecast(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    await sync_live_weather_for_site(db, site, force=False)
    forecasts = (
        db.query(WeatherRecord)
        .filter(WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(True))
        .order_by(WeatherRecord.forecast_horizon_hr)
        .all()
    )
    return forecasts


@router.get("/site/{site_id}/history", response_model=List[WeatherOut])
def get_site_weather_history(
    site_id: int,
    limit: int = Query(default=24, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    return (
        db.query(WeatherRecord)
        .filter(WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(False))
        .order_by(desc(WeatherRecord.recorded_at), desc(WeatherRecord.id))
        .limit(limit)
        .all()
    )


@router.post("/site/{site_id}/simulate")
def simulate_weather_deterioration(
    site_id: int,
    payload: WeatherSimulateRequest,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    overrides = payload.model_dump(exclude={"scenario"})
    rec = inject_simulated_weather(db, site, payload.scenario, overrides)

    workers = (
        db.query(Worker)
        .options(joinedload(Worker.skills))
        .filter(Worker.site_id == site.id, Worker.is_active.is_(True))
        .all()
    )
    tasks = (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.site_id == site.id)
        .all()
    )
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
    protection_res = evaluate_and_apply_protection(
        db=db,
        site=site,
        weather=rec,
        workers=workers,
        tasks=tasks,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        actor_user_id=current_user.id,
    )

    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="SIMULATED_WEATHER_INJECTED",
        resource_type="site",
        resource_id=site.id,
        details={"scenario": payload.scenario, "wind_chill_c": rec.wind_chill_c, "visibility_m": rec.visibility_m},
    )
    db.commit()
    return {
        "weather": WeatherOut.model_validate(rec),
        "data_source": "simulated",
        "protection_evaluation": protection_res,
    }


@router.post("/site/{site_id}/reset-live")
async def reset_to_live_weather(
    site_id: int,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    rec = await sync_live_weather_for_site(db, site, force=True)
    workers = (
        db.query(Worker)
        .options(joinedload(Worker.skills))
        .filter(Worker.site_id == site.id, Worker.is_active.is_(True))
        .all()
    )
    tasks = (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.site_id == site.id)
        .all()
    )
    org_cfg = current_user.organization.risk_config_json if current_user.organization else {}
    protection_res = evaluate_and_apply_protection(
        db=db,
        site=site,
        weather=rec,
        workers=workers,
        tasks=tasks,
        industry_type=site.industry_type,
        org_overrides=org_cfg,
        actor_user_id=current_user.id,
    )
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="WEATHER_RESET_TO_LIVE",
        resource_type="site",
        resource_id=site.id,
        details={"data_source": rec.data_source},
    )
    db.commit()
    return {
        "weather": WeatherOut.model_validate(rec),
        "data_source": rec.data_source,
        "protection_evaluation": protection_res,
    }
