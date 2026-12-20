from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    industry_type: Mapped[str] = mapped_column(String(50), nullable=False, default="construction")
    risk_config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    sites: Mapped[List["Site"]] = relationship("Site", back_populates="organization", cascade="all, delete-orphan")
    users: Mapped[List["User"]] = relationship("User", back_populates="organization", cascade="all, delete-orphan")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(20), nullable=False, default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    organization: Mapped["Organization"] = relationship("Organization", back_populates="users")
    role: Mapped["Role"] = relationship("Role")
    worker_profile: Mapped[Optional["Worker"]] = relationship("Worker", back_populates="user", uselist=False)


class Site(Base):
    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_site_org_code"),
        Index("ix_sites_org_active", "organization_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    industry_type: Mapped[str] = mapped_column(String(50), nullable=False, default="construction")
    elevation_m: Mapped[float] = mapped_column(Float, nullable=False, default=300.0)
    protection_mode_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    latest_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latest_risk_band: Mapped[str] = mapped_column(String(30), nullable=False, default="low")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    organization: Mapped["Organization"] = relationship("Organization", back_populates="sites")
    workers: Mapped[List["Worker"]] = relationship("Worker", back_populates="site", cascade="all, delete-orphan")
    tasks: Mapped[List["Task"]] = relationship("Task", back_populates="site", cascade="all, delete-orphan")


class Worker(Base):
    __tablename__ = "workers"
    __table_args__ = (
        UniqueConstraint("organization_id", "employee_code", name="uq_worker_org_code"),
        Index("ix_workers_site_active", "site_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True)
    employee_code: Mapped[str] = mapped_column(String(40), nullable=False)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    role_title: Mapped[str] = mapped_column(String(100), nullable=False, default="Field Technician")
    phone: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    cold_tolerance_level: Mapped[str] = mapped_column(String(30), nullable=False, default="standard")
    max_shift_hours: Mapped[float] = mapped_column(Float, nullable=False, default=8.0)
    max_continuous_exposure_min: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    current_exposure_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_rest_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    ppe_compliance_status: Mapped[str] = mapped_column(String(30), nullable=False, default="verified")
    protection_restricted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_available_today: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[Optional["User"]] = relationship("User", back_populates="worker_profile")
    site: Mapped["Site"] = relationship("Site", back_populates="workers")
    skills: Mapped[List["WorkerSkill"]] = relationship("WorkerSkill", back_populates="worker", cascade="all, delete-orphan")
    availability: Mapped[List["WorkerAvailability"]] = relationship(
        "WorkerAvailability", back_populates="worker", cascade="all, delete-orphan"
    )
    ppe_records: Mapped[List["PPERecord"]] = relationship("PPERecord", back_populates="worker", cascade="all, delete-orphan")


class WorkerSkill(Base):
    __tablename__ = "worker_skills"
    __table_args__ = (UniqueConstraint("worker_id", "skill_name", name="uq_worker_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name: Mapped[str] = mapped_column(String(80), nullable=False)
    certification_code: Mapped[str] = mapped_column(String(60), nullable=False, default="CERT-VALID")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    worker: Mapped["Worker"] = relationship("Worker", back_populates="skills")


class WorkerAvailability(Base):
    __tablename__ = "worker_availability"
    __table_args__ = (UniqueConstraint("worker_id", "day_of_week", name="uq_worker_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon..6=Sun
    start_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    end_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=17)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    worker: Mapped["Worker"] = relationship("Worker", back_populates="availability")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_site_status", "site_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    task_type: Mapped[str] = mapped_column(String(60), nullable=False, default="general_outdoor")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=3)  # 1 (lowest) .. 5 (highest)
    estimated_duration_min: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    min_staff_required: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    outdoor_exposure_level: Mapped[str] = mapped_column(String(30), nullable=False, default="high")  # indoor, sheltered, moderate, high, extreme
    machinery_involved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    depends_on_task_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    allowed_window_start: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    allowed_window_end: Mapped[int] = mapped_column(Integer, nullable=False, default=17)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")  # pending, scheduled, postponed, restricted, completed
    is_safety_restricted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    site: Mapped["Site"] = relationship("Site", back_populates="tasks")
    requirements: Mapped[Optional["TaskRequirement"]] = relationship(
        "TaskRequirement", back_populates="task", uselist=False, cascade="all, delete-orphan"
    )


class TaskRequirement(Base):
    __tablename__ = "task_requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, unique=True)
    required_skill: Mapped[str] = mapped_column(String(80), nullable=False, default="general_winter_ops")
    required_ppe_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    required_equipment: Mapped[str] = mapped_column(String(120), nullable=False, default="standard_kit")
    equipment_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    min_visibility_m: Mapped[float] = mapped_column(Float, nullable=False, default=200.0)
    max_wind_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=42.0)
    min_temp_c: Mapped[float] = mapped_column(Float, nullable=False, default=-15.0)

    task: Mapped["Task"] = relationship("Task", back_populates="requirements")


class WeatherRecord(Base):
    __tablename__ = "weather_records"
    __table_args__ = (Index("ix_weather_site_recorded", "site_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    feels_like_c: Mapped[float] = mapped_column(Float, nullable=False)
    wind_chill_c: Mapped[float] = mapped_column(Float, nullable=False)
    wind_speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    visibility_m: Mapped[float] = mapped_column(Float, nullable=False)
    precipitation_mm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    snowfall_cm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ice_risk_index: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    aqi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    condition_summary: Mapped[str] = mapped_column(String(120), nullable=False, default="Cold & Clear")
    data_source: Mapped[str] = mapped_column(String(30), nullable=False, default="live")  # live, cached, demo, simulated
    is_forecast: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    forecast_horizon_hr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    raw_payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (Index("ix_risk_site_scope_time", "site_id", "scope", "assessed_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    worker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=True, index=True)
    task_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True, index=True)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)  # site, worker, task
    deterministic_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_band: Mapped[str] = mapped_column(String(20), nullable=False)  # low, moderate, high, critical
    ml_predicted_band: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    ml_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ml_model_version: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    factor_breakdown_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    recommendations_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    data_source: Mapped[str] = mapped_column(String(30), nullable=False, default="live")
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Schedule(Base):
    __tablename__ = "schedules"
    __table_args__ = (Index("ix_schedules_site_created", "site_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    solver_status: Mapped[str] = mapped_column(String(30), nullable=False)  # OPTIMAL, FEASIBLE, INFEASIBLE, TIMEOUT, ERROR
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")  # draft, approved, rejected, superseded, infeasible
    baseline_avg_risk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    optimized_avg_risk: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_reduction_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    diagnostics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assignments: Mapped[List["ScheduleAssignment"]] = relationship(
        "ScheduleAssignment", back_populates="schedule", cascade="all, delete-orphan"
    )


class ScheduleAssignment(Base):
    __tablename__ = "schedule_assignments"
    __table_args__ = (Index("ix_assignments_schedule_worker", "schedule_id", "worker_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    worker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=True, index=True)
    task_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True)
    assignment_type: Mapped[str] = mapped_column(String(30), nullable=False, default="task")  # task, warming_break, postponed, baseline_comparison
    start_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    end_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    risk_score_at_assignment: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    acknowledged_by_worker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="assignments")


class ExposureLog(Base):
    __tablename__ = "exposure_logs"
    __table_args__ = (Index("ix_exposure_worker_time", "worker_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    log_type: Mapped[str] = mapped_column(String(40), nullable=False)  # exposure_increment, warming_break, hydration_break
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    ambient_temp_c: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PPERecord(Base):
    __tablename__ = "ppe_records"
    __table_args__ = (Index("ix_ppe_worker_time", "worker_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    checklist_json: Mapped[Dict[str, bool]] = mapped_column(JSON, nullable=False, default=dict)
    all_required_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    missing_items_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    worker: Mapped["Worker"] = relationship("Worker", back_populates="ppe_records")


class ProtectionEvent(Base):
    __tablename__ = "protection_events"
    __table_args__ = (Index("ix_protection_site_status", "site_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    worker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL"), nullable=True)
    trigger_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(30), nullable=False, default="critical")
    rule_violated: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    restricted_tasks_json: Mapped[List[int]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")  # active, cleared
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    cleared_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cleared_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    clearance_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class SafetyRecommendation(Base):
    __tablename__ = "safety_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    worker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="general")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="high")
    message_en: Mapped[str] = mapped_column(Text, nullable=False)
    message_hi: Mapped[str] = mapped_column(Text, nullable=False, default="")
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (Index("ix_incidents_org_status", "organization_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    reported_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    worker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL"), nullable=True)
    incident_type: Mapped[str] = mapped_column(String(60), nullable=False)  # hazard, missing_ppe, cold_stress, machinery, slip_ice
    severity: Mapped[str] = mapped_column(String(30), nullable=False, default="high")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")  # open, investigating, resolved
    manager_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_org_ack", "organization_id", "is_acknowledged"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    target_role: Mapped[str] = mapped_column(String(30), nullable=False, default="manager")
    target_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    related_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    severity: Mapped[str] = mapped_column(String(30), nullable=False, default="high")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    manager_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_cleared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cleared_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="in_app")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_cleared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cleared_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(40), nullable=False, default="delivered")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_org_time", "organization_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MLModelRun(Base):
    __tablename__ = "ml_model_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_version: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    dataset_source: Mapped[str] = mapped_column(String(80), nullable=False, default="synthetic_winter_occupational_v1")
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    precision_score: Mapped[float] = mapped_column(Float, nullable=False)
    recall_score: Mapped[float] = mapped_column(Float, nullable=False)
    f1_score: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_score: Mapped[float] = mapped_column(Float, nullable=False)
    confusion_matrix_json: Mapped[List[List[int]]] = mapped_column(JSON, nullable=False, default=list)
    feature_importances_json: Mapped[Dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VoiceInteraction(Base):
    __tablename__ = "voice_interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    copilot_role: Mapped[str] = mapped_column(String(20), nullable=False)  # manager | worker
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="en")
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    detected_intent: Mapped[str] = mapped_column(String(80), nullable=False)
    response_text: Mapped[str] = mapped_column(Text, nullable=False)
    grounded_facts_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VoicePendingAction(Base):
    __tablename__ = "voice_pending_actions"
    __table_args__ = (Index("ix_voice_pending_user_status", "user_id", "status"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sites.id", ondelete="SET NULL"), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    copilot_role: Mapped[str] = mapped_column(String(20), nullable=False)  # manager | worker
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")  # pending | executed | cancelled
    result_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
