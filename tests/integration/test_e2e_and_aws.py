import json
from pathlib import Path
import sys
from conftest import register_manager_and_site

SAM_DIR = Path(__file__).resolve().parents[2] / "infrastructure" / "sam" / "weather_watchdog"
sys.path.insert(0, str(SAM_DIR))
import handler as sam_handler  # noqa: E402


def test_end_to_end_demonstration_and_aws_integration(client):
    headers, site = register_manager_and_site(client, "e2e")

    # Add qualified worker & outdoor + indoor tasks
    w_res = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "E2E-1",
            "full_name": "Rohan E2E",
            "email": "rohan.e2e@wintershift.demo",
            "password": "WorkerPassword#1",
            "skills": [{"skill_name": "concrete_curing", "certification_code": "CC-1", "verified": True}],
        },
    ).json()
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "site_id": site["id"],
            "title": "Pier Concrete Curing",
            "priority": 5,
            "estimated_duration_min": 120,
            "outdoor_exposure_level": "high",
            "requirements": {"required_skill": "concrete_curing", "min_visibility_m": 200, "max_wind_kmh": 40, "min_temp_c": -12},
        },
    )

    # Mild weather -> assess -> optimize -> approve
    client.post(
        f"/api/v1/weather/site/{site['id']}/simulate",
        headers=headers,
        json={"scenario": "custom", "temperature_c": 0.0, "wind_speed_kmh": 12.0, "visibility_m": 4000.0, "humidity_pct": 60.0, "snowfall_cm": 0.0, "precipitation_mm": 0.0},
    )
    assess = client.post(f"/api/v1/risk/assess/site/{site['id']}", headers=headers)
    assert assess.status_code == 200

    opt = client.post(f"/api/v1/optimization/site/{site['id']}/run", headers=headers, json={}).json()
    assert opt["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert client.post(f"/api/v1/schedules/{opt['id']}/approve", headers=headers).status_code == 200

    # Worker logs in, views schedule, acknowledges task, logs break, asks copilot
    w_tok = client.post("/api/v1/auth/login", json={"email": "rohan.e2e@wintershift.demo", "password": "WorkerPassword#1"}).json()["access_token"]
    w_headers = {"Authorization": f"Bearer {w_tok}"}
    my_sched = client.get("/api/v1/schedules/worker/me", headers=w_headers).json()
    assert len(my_sched["assignments"]) >= 1
    first_task_assign = next(a for a in my_sched["assignments"] if a["assignment_type"] == "task")
    assert client.post(f"/api/v1/schedules/assignments/{first_task_assign['id']}/acknowledge", headers=w_headers).status_code == 200

    brk = client.post("/api/v1/exposure/log-break", headers=w_headers, json={"worker_id": w_res["id"], "log_type": "warming_break", "duration_minutes": 15})
    assert brk.status_code == 200

    # AWS Boto3 S3/SNS/CloudWatch self-test (Moto zero-cost harness)
    aws_res = client.post("/api/v1/system/aws-test", headers=headers)
    assert aws_res.status_code == 200
    aws_body = aws_res.json()
    assert aws_body["billing_impact_usd"] == 0.0
    assert aws_body["s3"]["object_count"] == 1
    assert aws_body["sns"]["message_id"]
    assert aws_body["cloudwatch"]["status"] == "logged"

    # AWS SAM Weather Watchdog lambda handler check
    sam_out = sam_handler.lambda_handler({"site_id": site["code"], "temperature_c": -16.0, "wind_speed_kmh": 35.0, "visibility_m": 150.0}, None)
    assert sam_out["statusCode"] == 200
    sam_payload = json.loads(sam_out["body"])
    assert sam_payload["protection_required"] is True
    assert len(sam_payload["triggers"]) == 2


def test_aws_service_http_endpoint_and_db_persistence(db_session, test_engine):
    """Verify real HTTP boto3 operations against Moto server process and DB persistence across fresh sessions."""
    import socket
    import subprocess
    import time
    import httpx
    from sqlalchemy.orm import sessionmaker
    from app.models.domain import Organization
    from app.services.aws_service import AWSIntegrationService

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    proc = subprocess.Popen(
        [sys.executable, "-m", "moto.server", "-H", "127.0.0.1", "-p", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(30):
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/moto-api/", timeout=1.0)
                if r.status_code < 500:
                    break
            except Exception:
                time.sleep(0.2)

        svc = AWSIntegrationService()
        svc.endpoint_url = f"http://127.0.0.1:{port}"
        svc.mode = "local_endpoint"
        res = svc.run_self_test()
        assert res["mode"] == "local_aws_endpoint"
        assert res["s3"]["status"] == "uploaded"
        assert res["sns"]["status"] == "published"
        assert res["cloudwatch"]["status"] == "logged"
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    # Persistence across fresh SQLAlchemy session
    org = Organization(name="Persistence Check Org", industry_type="municipal")
    db_session.add(org)
    db_session.commit()
    org_id = org.id
    db_session.close()

    FreshSession = sessionmaker(bind=test_engine)
    fresh = FreshSession()
    try:
        fetched = fresh.query(Organization).filter(Organization.id == org_id).first()
        assert fetched is not None
        assert fetched.name == "Persistence Check Org"
    finally:
        fresh.rollback()
        fresh.close()
