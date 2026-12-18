from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.models.domain import User
from app.services.aws_service import aws_service

router = APIRouter(prefix="/system", tags=["System & AWS Integration"])


@router.get("/status")
def system_status(current_user: User = Depends(get_current_user)):
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "operational_cycle": [
            "OBSERVE",
            "PREDICT",
            "VALIDATE",
            "OPTIMIZE",
            "COMMUNICATE",
            "PROTECT",
            "REASSESS",
        ],
        "weather_provider": settings.WEATHER_PROVIDER,
        "aws": {
            "region": settings.AWS_REGION,
            "integration_mode": settings.AWS_INTEGRATION_MODE,
            "endpoint_url": settings.AWS_ENDPOINT_URL or "embedded_local_harness",
            "s3_bucket": settings.AWS_S3_BUCKET,
            "cloudwatch_log_group": settings.AWS_CLOUDWATCH_LOG_GROUP,
            "zero_paid_spend_guard": True,
        },
        "prototype_notice": (
            "WinterShift is a prototype decision-support platform. "
            "Thresholds are configurable and ML predictions are experimental."
        ),
    }


@router.post("/aws-test")
def run_aws_integration_check(
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
):
    return aws_service.run_self_test()
