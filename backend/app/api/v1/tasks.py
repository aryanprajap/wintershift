from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.models.domain import Task, TaskRequirement, User
from app.schemas.domain import TaskCreate, TaskOut, TaskUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=List[TaskOut])
def list_tasks(
    site_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.organization_id == current_user.organization_id)
    )
    if site_id is not None:
        get_org_site(site_id, current_user, db)
        q = q.filter(Task.site_id == site_id)
    return q.order_by(Task.priority.desc(), Task.id).all()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(payload.site_id, current_user, db)
    task = Task(
        organization_id=current_user.organization_id,
        site_id=site.id,
        title=payload.title,
        description=payload.description,
        task_type=payload.task_type,
        priority=payload.priority,
        estimated_duration_min=payload.estimated_duration_min,
        min_staff_required=payload.min_staff_required,
        outdoor_exposure_level=payload.outdoor_exposure_level,
        machinery_involved=payload.machinery_involved,
        depends_on_task_id=payload.depends_on_task_id,
        allowed_window_start=payload.allowed_window_start,
        allowed_window_end=payload.allowed_window_end,
    )
    db.add(task)
    db.flush()

    req = TaskRequirement(
        task_id=task.id,
        required_skill=payload.requirements.required_skill,
        required_ppe_json=payload.requirements.required_ppe_json,
        required_equipment=payload.requirements.required_equipment,
        equipment_available=payload.requirements.equipment_available,
        min_visibility_m=payload.requirements.min_visibility_m,
        max_wind_kmh=payload.requirements.max_wind_kmh,
        min_temp_c=payload.requirements.min_temp_c,
    )
    db.add(req)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="TASK_CREATED",
        resource_type="task",
        resource_id=task.id,
        details={"title": task.title, "site_id": site.id},
    )
    db.commit()
    return (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.id == task.id)
        .first()
    )


@router.get("/{task_id}", response_model=TaskOut)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.id == task_id, Task.organization_id == current_user.organization_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    task = (
        db.query(Task)
        .options(joinedload(Task.requirements))
        .filter(Task.id == task_id, Task.organization_id == current_user.organization_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")

    data = payload.model_dump(exclude_none=True, exclude={"requirements"})
    for field, val in data.items():
        setattr(task, field, val)
    if payload.requirements and task.requirements:
        for rf, rv in payload.requirements.model_dump().items():
            setattr(task.requirements, rf, rv)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="TASK_UPDATED",
        resource_type="task",
        resource_id=task.id,
        details=data,
    )
    db.commit()
    db.refresh(task)
    return task
