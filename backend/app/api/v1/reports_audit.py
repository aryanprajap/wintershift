from datetime import datetime, timezone
from typing import List, Literal
from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_org_site, require_roles
from app.db.session import get_db
from app.models.domain import AuditLog, User
from app.schemas.domain import AuditLogOut
from app.services.audit_service import record_audit_log
from app.services.aws_service import aws_service
from app.services.report_service import build_site_operational_report, render_report_csv

router = APIRouter(tags=["Reports & Audit"])


@router.get("/reports/site/{site_id}/summary")
def get_site_report_summary(
    site_id: int,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    return build_site_operational_report(db, site)


@router.post("/reports/site/{site_id}/export")
def export_site_report(
    site_id: int,
    fmt: Literal["json", "csv"] = "json",
    archive_s3: bool = True,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    site = get_org_site(site_id, current_user, db)
    report = build_site_operational_report(db, site)

    s3_result = None
    if archive_s3:
        key = f"reports/site-{site.code}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
        s3_result = aws_service.upload_json_artifact(key, report)

    record_audit_log(
        db=db,
        organization_id=site.organization_id,
        actor_user_id=current_user.id,
        action="REPORT_EXPORTED",
        resource_type="site",
        resource_id=site.id,
        details={"format": fmt, "s3": s3_result},
    )
    db.commit()

    if fmt == "csv":
        return PlainTextResponse(content=render_report_csv(report), media_type="text/csv")
    return {"report": report, "aws_archive": s3_result}


@router.get("/audit", response_model=List[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    return (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == current_user.organization_id)
        .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
