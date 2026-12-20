from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & Users ---
class RegisterRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    industry_type: Literal["construction", "logistics", "municipal"] = "construction"
    full_name: str = Field(min_length=2, max_length=140)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Literal["en", "hi", "hinglish"] = "en"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(ORMBase):
    id: int
    organization_id: int
    email: str
    full_name: str
    role: str
    preferred_language: str
    is_active: bool
    worker_id: Optional[int] = None
    manager_name: Optional[str] = None
    supervisor_name: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class OrganizationOut(ORMBase):
    id: int
    name: str
    industry_type: str
    risk_config_json: Dict[str, Any]
    created_at: datetime


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry_type: Optional[Literal["construction", "logistics", "municipal"]] = None
    risk_config_json: Optional[Dict[str, Any]] = None


# --- Sites ---
class SiteCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    code: str = Field(min_length=2, max_length=40)
    city: str = Field(min_length=2, max_length=100)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    industry_type: Literal["construction", "logistics", "municipal"] = "construction"
    elevation_m: float = 300.0


class SiteUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    industry_type: Optional[Literal["construction", "logistics", "municipal"]] = None
    is_active: Optional[bool] = None


class SiteOut(ORMBase):
    id: int
    organization_id: int
    name: str
    code: str
    city: str
    latitude: float
    longitude: float
    industry_type: str
    elevation_m: float
    protection_mode_active: bool
    latest_risk_score: float
    latest_risk_band: str
    is_active: bool
    created_at: datetime


# --- Workers, Skills, Availability ---
class WorkerSkillCreate(BaseModel):
    skill_name: str = Field(min_length=2, max_length=80)
    certification_code: str = Field(default="CERT-VALID", max_length=60)
    verified: bool = True


class WorkerSkillOut(ORMBase):
    id: int
    skill_name: str
    certification_code: str
    verified: bool
    expires_at: Optional[datetime] = None


class WorkerAvailabilityIn(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    is_available: bool = True


class WorkerAvailabilityOut(ORMBase):
    id: int
    day_of_week: int
    start_hour: int
    end_hour: int
    is_available: bool


class WorkerCreate(BaseModel):
    site_id: int
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=140)
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role_title: str = "Field Technician"
    phone: str = ""
    cold_tolerance_level: Literal["low", "standard", "high"] = "standard"
    max_shift_hours: float = Field(default=8.0, ge=2.0, le=12.0)
    max_continuous_exposure_min: int = Field(default=60, ge=15, le=180)
    min_rest_minutes: int = Field(default=15, ge=10, le=60)
    skills: List[WorkerSkillCreate] = Field(default_factory=list)


class WorkerUpdate(BaseModel):
    site_id: Optional[int] = None
    role_title: Optional[str] = None
    cold_tolerance_level: Optional[Literal["low", "standard", "high"]] = None
    max_shift_hours: Optional[float] = Field(default=None, ge=2.0, le=12.0)
    max_continuous_exposure_min: Optional[int] = Field(default=None, ge=15, le=180)
    ppe_compliance_status: Optional[Literal["verified", "missing_ppe", "pending"]] = None
    is_available_today: Optional[bool] = None
    is_active: Optional[bool] = None


class WorkerOut(ORMBase):
    id: int
    organization_id: int
    site_id: int
    user_id: Optional[int] = None
    employee_code: str
    full_name: str
    role_title: str
    phone: str
    cold_tolerance_level: str
    max_shift_hours: float
    max_continuous_exposure_min: int
    current_exposure_min: int
    min_rest_minutes: int
    ppe_compliance_status: str
    protection_restricted: bool
    is_available_today: bool
    is_active: bool
    skills: List[WorkerSkillOut] = Field(default_factory=list)
    availability: List[WorkerAvailabilityOut] = Field(default_factory=list)


# --- Tasks ---
class TaskRequirementIn(BaseModel):
    required_skill: str = "general_winter_ops"
    required_ppe_json: List[str] = Field(default_factory=lambda: ["insulated_thermal_jacket", "cold_weather_gloves"])
    required_equipment: str = "standard_kit"
    equipment_available: bool = True
    min_visibility_m: float = 200.0
    max_wind_kmh: float = 42.0
    min_temp_c: float = -15.0


class TaskRequirementOut(ORMBase):
    id: int
    required_skill: str
    required_ppe_json: List[str]
    required_equipment: str
    equipment_available: bool
    min_visibility_m: float
    max_wind_kmh: float
    min_temp_c: float


class TaskCreate(BaseModel):
    site_id: int
    title: str = Field(min_length=2, max_length=160)
    description: str = ""
    task_type: str = "general_outdoor"
    priority: int = Field(default=3, ge=1, le=5)
    estimated_duration_min: int = Field(default=120, ge=30, le=480)
    min_staff_required: int = Field(default=1, ge=1, le=20)
    outdoor_exposure_level: Literal["indoor", "sheltered", "moderate", "high", "extreme"] = "high"
    machinery_involved: bool = False
    depends_on_task_id: Optional[int] = None
    allowed_window_start: int = Field(default=7, ge=0, le=22)
    allowed_window_end: int = Field(default=17, ge=1, le=24)
    requirements: TaskRequirementIn = Field(default_factory=TaskRequirementIn)


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=1, le=5)
    status: Optional[Literal["pending", "scheduled", "postponed", "restricted", "completed"]] = None
    outdoor_exposure_level: Optional[Literal["indoor", "sheltered", "moderate", "high", "extreme"]] = None
    machinery_involved: Optional[bool] = None
    is_safety_restricted: Optional[bool] = None
    requirements: Optional[TaskRequirementIn] = None


class TaskOut(ORMBase):
    id: int
    organization_id: int
    site_id: int
    title: str
    description: str
    task_type: str
    priority: int
    estimated_duration_min: int
    min_staff_required: int
    outdoor_exposure_level: str
    machinery_involved: bool
    depends_on_task_id: Optional[int] = None
    allowed_window_start: int
    allowed_window_end: int
    status: str
    is_safety_restricted: bool
    requirements: Optional[TaskRequirementOut] = None


# --- Weather ---
class WeatherOut(ORMBase):
    id: int
    site_id: int
    recorded_at: datetime
    temperature_c: float
    feels_like_c: float
    wind_chill_c: float
    wind_speed_kmh: float
    humidity_pct: float
    visibility_m: float
    precipitation_mm: float
    snowfall_cm: float
    ice_risk_index: float
    aqi: Optional[int] = None
    condition_summary: str
    data_source: str
    is_forecast: bool
    forecast_horizon_hr: int


class WeatherSimulateRequest(BaseModel):
    scenario: Literal["extreme_cold", "dense_fog", "high_wind", "blizzard", "custom"] = "extreme_cold"
    temperature_c: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    visibility_m: Optional[float] = None
    humidity_pct: Optional[float] = None
    snowfall_cm: Optional[float] = None
    precipitation_mm: Optional[float] = None


# --- Risk & ML ---
class RiskAssessmentOut(ORMBase):
    id: int
    site_id: int
    worker_id: Optional[int] = None
    task_id: Optional[int] = None
    scope: str
    deterministic_score: float
    risk_band: str
    ml_predicted_band: Optional[str] = None
    ml_confidence: Optional[float] = None
    ml_model_version: Optional[str] = None
    factor_breakdown_json: Dict[str, Any]
    recommendations_json: List[str]
    data_source: str
    assessed_at: datetime


class MLModelRunOut(ORMBase):
    model_version: str
    dataset_source: str
    sample_count: int
    precision_score: float
    recall_score: float
    f1_score: float
    accuracy_score: float
    confusion_matrix_json: List[List[int]]
    feature_importances_json: Dict[str, float]
    artifact_path: str
    trained_at: datetime


# --- Optimization & Schedules ---
class ScheduleAssignmentOut(ORMBase):
    id: int
    schedule_id: int
    worker_id: Optional[int] = None
    task_id: Optional[int] = None
    assignment_type: str
    start_hour: int
    end_hour: int
    risk_score_at_assignment: float
    acknowledged_by_worker: bool
    acknowledged_at: Optional[datetime] = None
    notes: str


class ScheduleOut(ORMBase):
    id: int
    site_id: int
    solver_status: str
    status: str
    baseline_avg_risk: float
    optimized_avg_risk: float
    risk_reduction_pct: float
    utilization_pct: float
    explanation_summary: str
    diagnostics_json: Dict[str, Any]
    created_at: datetime
    approved_at: Optional[datetime] = None
    assignments: List[ScheduleAssignmentOut] = Field(default_factory=list)


class OptimizationRunRequest(BaseModel):
    shift_start_hour: int = Field(default=7, ge=0, le=20)
    shift_end_hour: int = Field(default=17, ge=4, le=24)
    timeout_seconds: float = Field(default=5.0, ge=0.5, le=30.0)


class ScheduleActionRequest(BaseModel):
    reason: str = ""


# --- Protection, PPE, Exposure, Incidents, Alerts ---
class ProtectionEventOut(ORMBase):
    id: int
    site_id: int
    worker_id: Optional[int] = None
    trigger_type: str
    severity: str
    rule_violated: str
    description: str
    restricted_tasks_json: List[int]
    status: str
    activated_at: datetime
    cleared_at: Optional[datetime] = None
    cleared_by_user_id: Optional[int] = None
    clearance_notes: str


class ProtectionClearRequest(BaseModel):
    clearance_notes: str = Field(min_length=5, max_length=500)


class PPEChecklistRequest(BaseModel):
    worker_id: int
    site_id: int
    checklist: Dict[str, bool]


class MissingPPERequest(BaseModel):
    worker_id: Optional[int] = None
    site_id: Optional[int] = None
    missing_items: List[str] = Field(min_length=1)
    notes: str = ""


class BreakLogRequest(BaseModel):
    worker_id: Optional[int] = None
    log_type: Literal["warming_break", "hydration_break", "exposure_increment"] = "warming_break"
    duration_minutes: int = Field(default=15, ge=5, le=240)
    notes: str = ""


class IncidentCreate(BaseModel):
    site_id: int
    worker_id: Optional[int] = None
    incident_type: Literal["hazard", "missing_ppe", "cold_stress", "machinery", "slip_ice"] = "hazard"
    severity: Literal["low", "moderate", "high", "critical"] = "high"
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=5)


class IncidentUpdate(BaseModel):
    status: Literal["open", "investigating", "resolved"]
    manager_response: Optional[str] = Field(default=None, max_length=600)


class IncidentOut(ORMBase):
    id: int
    site_id: int
    worker_id: Optional[int] = None
    incident_type: str
    severity: str
    title: str
    description: str
    status: str
    manager_response: str = ""
    created_at: datetime
    resolved_at: Optional[datetime] = None


class AlertRespondRequest(BaseModel):
    response: str = Field(min_length=1, max_length=600)
    acknowledge: bool = True


class AlertOut(ORMBase):
    id: int
    site_id: int
    target_role: str
    target_user_id: Optional[int] = None
    related_user_id: Optional[int] = None
    alert_type: str = "general"
    severity: str
    title: str
    message: str
    manager_response: str = ""
    responded_at: Optional[datetime] = None
    is_acknowledged: bool
    is_cleared: bool = False
    cleared_at: Optional[datetime] = None
    created_at: datetime


class NotificationOut(ORMBase):
    id: int
    user_id: int
    channel: str
    title: str
    body: str
    is_read: bool
    is_cleared: bool = False
    cleared_at: Optional[datetime] = None
    delivery_status: str
    created_at: datetime


# --- Voice Copilot ---
class VoiceQueryRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "hi", "hinglish"] = "en"
    site_id: Optional[int] = None
    session_id: Optional[str] = None
    pending_action_id: Optional[str] = None


class VoiceActionRequest(BaseModel):
    action_id: str = Field(min_length=4, max_length=80)


class VoiceQueryResponse(BaseModel):
    copilot_role: str
    language: str
    detected_intent: str
    response_text: str
    speech_text: str
    grounded_facts: Dict[str, Any]
    suggested_prompts: List[str]
    follow_up_questions: List[str] = Field(default_factory=list)
    engine_used: str = "smart_local"
    pending_action: Optional[Dict[str, Any]] = None
    executed_action: Optional[Dict[str, Any]] = None
    disclaimer: str


# --- Audit & Reports ---
class AuditLogOut(ORMBase):
    id: int
    actor_user_id: Optional[int] = None
    action: str
    resource_type: str
    resource_id: str
    details_json: Dict[str, Any]
    created_at: datetime
