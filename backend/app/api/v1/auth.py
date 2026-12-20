from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.session import get_db
from app.industry_configs.presets import get_industry_config
from app.models.domain import Organization, Role, User
from app.schemas.domain import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _org_leadership(db: Session | None, org_id: int) -> tuple[str | None, str | None]:
    if db is None:
        return None, None
    users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.organization_id == org_id, User.is_active.is_(True))
        .order_by(User.id)
        .all()
    )
    mgr = next((u.full_name for u in users if u.role and u.role.name in ("manager", "admin")), None)
    sup = next((u.full_name for u in users if u.role and u.role.name == "supervisor"), None)
    return mgr, sup


def _user_to_out(user: User, db: Session | None = None) -> UserOut:
    mgr_name, sup_name = _org_leadership(db, user.organization_id)
    return UserOut(
        id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "worker",
        preferred_language=user.preferred_language,
        is_active=user.is_active,
        worker_id=user.worker_profile.id if user.worker_profile else None,
        manager_name=mgr_name,
        supervisor_name=sup_name,
    )


def _ensure_default_roles(db: Session) -> dict[str, Role]:
    defaults = {
        "admin": "Organization Administrator",
        "manager": "Operations & Workforce Manager",
        "supervisor": "Site Safety Supervisor",
        "worker": "Field Worker",
    }
    roles = {r.name: r for r in db.query(Role).all()}
    created = False
    for name, desc in defaults.items():
        if name not in roles:
            r = Role(name=name, description=desc)
            db.add(r)
            roles[name] = r
            created = True
    if created:
        db.commit()
        for r in roles.values():
            db.refresh(r)
    return roles


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(enforce_auth_rate_limit)])
def register_manager(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    if db.query(Organization).filter(Organization.name == payload.organization_name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization name already exists.")

    roles = _ensure_default_roles(db)
    preset = get_industry_config(payload.industry_type)
    org = Organization(
        name=payload.organization_name,
        industry_type=payload.industry_type,
        risk_config_json={"thresholds": preset["thresholds"], "weights": preset["weights"]},
    )
    db.add(org)
    db.flush()

    user = User(
        organization_id=org.id,
        role_id=roles["manager"].id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db=db,
        organization_id=org.id,
        actor_user_id=user.id,
        action="MANAGER_REGISTERED",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "industry_type": payload.industry_type},
    )
    db.commit()

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.worker_profile))
        .filter(User.id == user.id)
        .first()
    )
    claims = {"org_id": user.organization_id, "role": "manager"}
    return TokenResponse(
        access_token=create_token(str(user.id), "access", claims),
        refresh_token=create_token(str(user.id), "refresh", claims),
        user=_user_to_out(user, db),
    )


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(enforce_auth_rate_limit)])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.worker_profile))
        .filter(User.email == payload.email.lower())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")

    role_name = user.role.name if user.role else "worker"
    claims = {"org_id": user.organization_id, "role": role_name}
    record_audit_log(
        db=db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=user.id,
        details={"role": role_name},
    )
    db.commit()
    return TokenResponse(
        access_token=create_token(str(user.id), "access", claims),
        refresh_token=create_token(str(user.id), "refresh", claims),
        user=_user_to_out(user, db),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = decoded.get("sub")
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.worker_profile))
        .filter(User.id == int(user_id), User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer active.")
    role_name = user.role.name if user.role else "worker"
    claims = {"org_id": user.organization_id, "role": role_name}
    return TokenResponse(
        access_token=create_token(str(user.id), "access", claims),
        refresh_token=create_token(str(user.id), "refresh", claims),
        user=_user_to_out(user, db),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _user_to_out(current_user, db)
