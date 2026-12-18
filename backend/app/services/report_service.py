import csv
from datetime import datetime, timezone
import io
from typing import Any, Dict
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.domain import (
    Alert,
    AuditLog,
    Incident,
    ProtectionEvent,
    RiskAssessment,
    Schedule,
    Site,
    Task,
    Worker,
)
from app.services.weather_service import get_latest_site_weather


def build_site_operational_report(db: Session, site: Site) -> Dict[str, Any]:
    """Compile comprehensive operational, risk, optimization, and safety clearance report."""
    weather = get_latest_site_weather(db, site.id)
    workers = db.query(Worker).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
    tasks = db.query(Task).filter(Task.site_id == site.id).all()
    latest_schedule = (
        db.query(Schedule).filter(Schedule.site_id == site.id).order_by(desc(Schedule.created_at)).first()
    )
    protection_events = (
        db.query(ProtectionEvent)
        .filter(ProtectionEvent.site_id == site.id)
        .order_by(desc(ProtectionEvent.activated_at))
        .limit(20)
        .all()
    )
    incidents = (
        db.query(Incident).filter(Incident.site_id == site.id).order_by(desc(Incident.created_at)).limit(20).all()
    )
    alerts = db.query(Alert).filter(Alert.site_id == site.id).order_by(desc(Alert.created_at)).limit(20).all()
    recent_risk = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.site_id == site.id, RiskAssessment.scope == "site")
        .order_by(desc(RiskAssessment.assessed_at))
        .first()
    )
    audit_count = db.query(AuditLog).filter(AuditLog.organization_id == site.organization_id).count()

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "site": {
            "id": site.id,
            "name": site.name,
            "code": site.code,
            "city": site.city,
            "industry_type": site.industry_type,
            "protection_mode_active": site.protection_mode_active,
            "latest_risk_score": site.latest_risk_score,
            "latest_risk_band": site.latest_risk_band,
        },
        "weather": {
            "data_source": weather.data_source if weather else "unavailable",
            "temperature_c": weather.temperature_c if weather else None,
            "wind_chill_c": weather.wind_chill_c if weather else None,
            "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
            "visibility_m": weather.visibility_m if weather else None,
            "condition_summary": weather.condition_summary if weather else "N/A",
        },
        "workforce_summary": {
            "total_workers": len(workers),
            "available_today": sum(1 for w in workers if w.is_available_today),
            "ppe_verified": sum(1 for w in workers if w.ppe_compliance_status == "verified"),
            "ppe_missing": sum(1 for w in workers if w.ppe_compliance_status != "verified"),
            "protection_restricted_workers": sum(1 for w in workers if w.protection_restricted),
        },
        "tasks_summary": {
            "total_tasks": len(tasks),
            "restricted_tasks": sum(1 for t in tasks if t.is_safety_restricted),
            "completed_tasks": sum(1 for t in tasks if t.status == "completed"),
        },
        "latest_optimization": {
            "schedule_id": latest_schedule.id if latest_schedule else None,
            "solver_status": latest_schedule.solver_status if latest_schedule else None,
            "status": latest_schedule.status if latest_schedule else None,
            "baseline_avg_risk": latest_schedule.baseline_avg_risk if latest_schedule else None,
            "optimized_avg_risk": latest_schedule.optimized_avg_risk if latest_schedule else None,
            "risk_reduction_pct": latest_schedule.risk_reduction_pct if latest_schedule else None,
            "utilization_pct": latest_schedule.utilization_pct if latest_schedule else None,
        },
        "latest_site_risk_factors": recent_risk.factor_breakdown_json if recent_risk else {},
        "protection_events_total": len(protection_events),
        "active_protection_events": sum(1 for e in protection_events if e.status == "active"),
        "open_incidents": sum(1 for i in incidents if i.status != "resolved"),
        "unacknowledged_alerts": sum(1 for a in alerts if not a.is_acknowledged),
        "audit_events_count": audit_count,
    }


def render_report_csv(report: Dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric", "Value"])
    for section, data in report.items():
        if isinstance(data, dict):
            for k, v in data.items():
                writer.writerow([section, k, v])
        else:
            writer.writerow(["meta", section, data])
    return buf.getvalue()
