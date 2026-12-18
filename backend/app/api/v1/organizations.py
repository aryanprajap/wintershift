from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.industry_configs.presets import INDUSTRY_PRESETS, get_industry_config
from app.models.domain import Organization, User
from app.schemas.domain import OrganizationOut, OrganizationUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("/industry-presets")
def list_industry_presets():
    return {"presets": INDUSTRY_PRESETS}


@router.get("/current", response_model=OrganizationOut)
def get_current_organization(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    return org


@router.patch("/current", response_model=OrganizationOut)
def update_current_organization(
    payload: OrganizationUpdate,
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")

    if payload.name:
        org.name = payload.name
    if payload.industry_type:
        org.industry_type = payload.industry_type
        if payload.risk_config_json is None:
            preset = get_industry_config(payload.industry_type)
            org.risk_config_json = {"thresholds": preset["thresholds"], "weights": preset["weights"]}
    if payload.risk_config_json is not None:
        merged = dict(org.risk_config_json or {})
        merged.update(payload.risk_config_json)
        org.risk_config_json = merged

    record_audit_log(
        db=db,
        organization_id=org.id,
        actor_user_id=current_user.id,
        action="ORGANIZATION_UPDATED",
        resource_type="organization",
        resource_id=org.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(org)
    return org
