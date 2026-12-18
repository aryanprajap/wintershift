from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.models.domain import Site, User
from app.schemas.domain import SiteCreate, SiteOut, SiteUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/sites", tags=["Sites"])


@router.get("", response_model=List[SiteOut])
def list_sites(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Site)
        .filter(Site.organization_id == current_user.organization_id)
        .order_by(Site.id)
        .all()
    )


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_site(
    payload: SiteCreate,
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    exists = (
        db.query(Site)
        .filter(Site.organization_id == current_user.organization_id, Site.code == payload.code.upper())
        .first()
    )
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Site code already exists.")

    site = Site(
        organization_id=current_user.organization_id,
        name=payload.name,
        code=payload.code.upper(),
        city=payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        industry_type=payload.industry_type,
        elevation_m=payload.elevation_m,
    )
    db.add(site)
    db.flush()
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="SITE_CREATED",
        resource_type="site",
        resource_id=site.id,
        details={"code": site.code, "city": site.city},
    )
    db.commit()
    db.refresh(site)
    return site


@router.get("/{site_id}", response_model=SiteOut)
def get_site(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_org_site(site_id, current_user, db)


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(
    site_id: int,
    payload: SiteUpdate,
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(site, field, val)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="SITE_UPDATED",
        resource_type="site",
        resource_id=site.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(site)
    return site
