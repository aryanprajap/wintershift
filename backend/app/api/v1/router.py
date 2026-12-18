from fastapi import APIRouter

from app.api.v1 import (
    auth,
    incidents_alerts,
    ml,
    optimization,
    organizations,
    ppe_exposure,
    protection,
    reports_audit,
    risk,
    sites,
    system,
    tasks,
    voice,
    weather,
    workers,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(sites.router)
api_router.include_router(workers.router)
api_router.include_router(tasks.router)
api_router.include_router(weather.router)
api_router.include_router(risk.router)
api_router.include_router(ml.router)
api_router.include_router(optimization.router)
api_router.include_router(protection.router)
api_router.include_router(ppe_exposure.router)
api_router.include_router(incidents_alerts.router)
api_router.include_router(voice.router)
api_router.include_router(reports_audit.router)
api_router.include_router(system.router)
