from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site, require_roles
from app.api.v1.auth import _ensure_default_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models.domain import User, Worker, WorkerAvailability, WorkerSkill
from app.schemas.domain import (
    WorkerAvailabilityIn,
    WorkerAvailabilityOut,
    WorkerCreate,
    WorkerOut,
    WorkerSkillCreate,
    WorkerSkillOut,
    WorkerUpdate,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/workers", tags=["Workers"])


@router.get("", response_model=List[WorkerOut])
def list_workers(
    site_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.availability))
        .filter(Worker.organization_id == current_user.organization_id)
    )
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and current_user.worker_profile:
        q = q.filter(Worker.id == current_user.worker_profile.id)
    elif site_id is not None:
        get_org_site(site_id, current_user, db)
        q = q.filter(Worker.site_id == site_id)
    return q.order_by(Worker.id).all()


@router.post("", response_model=WorkerOut, status_code=status.HTTP_201_CREATED)
def create_worker(
    payload: WorkerCreate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(payload.site_id, current_user, db)
    if (
        db.query(Worker)
        .filter(Worker.organization_id == current_user.organization_id, Worker.employee_code == payload.employee_code)
        .first()
    ):
        raise HTTPException(status_code=409, detail="Employee code already exists in organization.")

    user_id = None
    if payload.email:
        if db.query(User).filter(User.email == payload.email.lower()).first():
            raise HTTPException(status_code=409, detail="Worker email already exists.")
        roles = _ensure_default_roles(db)
        new_user = User(
            organization_id=current_user.organization_id,
            role_id=roles["worker"].id,
            email=payload.email.lower(),
            full_name=payload.full_name,
            password_hash=hash_password(payload.password or "WinterWorker#2026"),
            preferred_language="en",
        )
        db.add(new_user)
        db.flush()
        user_id = new_user.id

    worker = Worker(
        organization_id=current_user.organization_id,
        site_id=site.id,
        user_id=user_id,
        employee_code=payload.employee_code,
        full_name=payload.full_name,
        role_title=payload.role_title,
        phone=payload.phone,
        cold_tolerance_level=payload.cold_tolerance_level,
        max_shift_hours=payload.max_shift_hours,
        max_continuous_exposure_min=payload.max_continuous_exposure_min,
        min_rest_minutes=payload.min_rest_minutes,
    )
    db.add(worker)
    db.flush()

    for sk in payload.skills:
        db.add(
            WorkerSkill(
                worker_id=worker.id,
                skill_name=sk.skill_name,
                certification_code=sk.certification_code,
                verified=sk.verified,
            )
        )
    for dow in range(7):
        db.add(
            WorkerAvailability(
                worker_id=worker.id,
                day_of_week=dow,
                start_hour=7,
                end_hour=17,
                is_available=(dow < 6),
            )
        )

    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="WORKER_CREATED",
        resource_type="worker",
        resource_id=worker.id,
        details={"employee_code": worker.employee_code, "site_id": site.id},
    )
    db.commit()
    return (
        db.query(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.availability))
        .filter(Worker.id == worker.id)
        .first()
    )


@router.get("/{worker_id}", response_model=WorkerOut)
def get_worker(
    worker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.availability))
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    role_name = current_user.role.name if current_user.role else "worker"
    if role_name == "worker" and (not current_user.worker_profile or current_user.worker_profile.id != worker.id):
        raise HTTPException(status_code=403, detail="Workers can view only their own profile.")
    return worker


@router.patch("/{worker_id}", response_model=WorkerOut)
def update_worker(
    worker_id: int,
    payload: WorkerUpdate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.availability))
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    if payload.site_id is not None:
        get_org_site(payload.site_id, current_user, db)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(worker, field, val)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="WORKER_UPDATED",
        resource_type="worker",
        resource_id=worker.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(worker)
    return worker


@router.post("/{worker_id}/skills", response_model=WorkerSkillOut, status_code=status.HTTP_201_CREATED)
def add_worker_skill(
    worker_id: int,
    payload: WorkerSkillCreate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    existing = (
        db.query(WorkerSkill)
        .filter(WorkerSkill.worker_id == worker_id, WorkerSkill.skill_name == payload.skill_name)
        .first()
    )
    if existing:
        existing.certification_code = payload.certification_code
        existing.verified = payload.verified
        db.commit()
        db.refresh(existing)
        return existing

    skill = WorkerSkill(
        worker_id=worker_id,
        skill_name=payload.skill_name,
        certification_code=payload.certification_code,
        verified=payload.verified,
    )
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill


@router.put("/{worker_id}/availability", response_model=List[WorkerAvailabilityOut])
def set_worker_availability(
    worker_id: int,
    windows: List[WorkerAvailabilityIn],
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(Worker)
        .filter(Worker.id == worker_id, Worker.organization_id == current_user.organization_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    db.query(WorkerAvailability).filter(WorkerAvailability.worker_id == worker_id).delete()
    created = []
    for win in windows:
        row = WorkerAvailability(
            worker_id=worker_id,
            day_of_week=win.day_of_week,
            start_hour=win.start_hour,
            end_hour=win.end_hour,
            is_available=win.is_available,
        )
        db.add(row)
        created.append(row)
    db.commit()
    for row in created:
        db.refresh(row)
    return created
