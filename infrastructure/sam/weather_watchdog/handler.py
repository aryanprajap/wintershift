import json
import os
from datetime import datetime, timezone
from typing import Any, Dict

import boto3


def compute_wind_chill(temp_c: float, wind_kmh: float) -> float:
    if temp_c <= 10.0 and wind_kmh > 4.8:
        v_pow = wind_kmh ** 0.16
        return round(13.12 + 0.6215 * temp_c - 11.37 * v_pow + 0.3965 * temp_c * v_pow, 1)
    return round(temp_c, 1)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    AWS SAM Lambda Watchdog handler.
    Evaluates site weather payloads against configurable winter thresholds and optionally
    dispatches SNS alerts when Protection Mode thresholds are breached.
    """
    cold_cutoff = float(os.environ.get("EXTREME_COLD_CUTOFF_C", "-12.0"))
    fog_cutoff = float(os.environ.get("DENSE_FOG_CUTOFF_M", "200.0"))

    site_id = event.get("site_id", "HTV-01")
    temp_c = float(event.get("temperature_c", -5.0))
    wind_kmh = float(event.get("wind_speed_kmh", 20.0))
    visibility_m = float(event.get("visibility_m", 1000.0))
    wind_chill_c = compute_wind_chill(temp_c, wind_kmh)

    triggers = []
    if wind_chill_c <= cold_cutoff:
        triggers.append(f"EXTREME_COLD_WIND_CHILL ({wind_chill_c}C <= {cold_cutoff}C)")
    if visibility_m < fog_cutoff:
        triggers.append(f"DENSE_FOG_VISIBILITY ({visibility_m}m < {fog_cutoff}m)")

    protection_required = len(triggers) > 0
    sns_topic_arn = os.environ.get("SNS_TOPIC_ARN", "")
    sns_status = "skipped_no_topic"

    if protection_required and sns_topic_arn:
        kwargs: Dict[str, Any] = {"region_name": os.environ.get("AWS_REGION", "ap-south-1")}
        endpoint_url = os.environ.get("AWS_ENDPOINT_URL")
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
            kwargs["aws_access_key_id"] = "test"
            kwargs["aws_secret_access_key"] = "test"
        sns = boto3.client("sns", **kwargs)
        sns.publish(
            TopicArn=sns_topic_arn,
            Subject=f"WinterShift Watchdog Alert: {site_id}",
            Message=json.dumps({"site_id": site_id, "triggers": triggers}),
        )
        sns_status = "published"

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "site_id": site_id,
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
                "wind_chill_c": wind_chill_c,
                "visibility_m": visibility_m,
                "protection_required": protection_required,
                "triggers": triggers,
                "sns_status": sns_status,
            }
        ),
    }
