from conftest import register_manager_and_site


def test_dual_voice_copilots_en_hi_hinglish_and_privacy(client):
    headers, site = register_manager_and_site(client, "vc")

    client.post(
        f"/api/v1/weather/site/{site['id']}/simulate",
        headers=headers,
        json={"scenario": "dense_fog"},
    )

    # Create two workers
    w1 = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "V-1",
            "full_name": "Rohan Kumar",
            "email": "rohan.v@wintershift.demo",
            "password": "WorkerPassword#1",
        },
    ).json()
    assert w1["id"] > 0

    # Manager queries in Hinglish & English
    m_en = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "Who are the highest risk workers right now?", "language": "en", "site_id": site["id"]},
    )
    assert m_en.status_code == 200
    assert m_en.json()["copilot_role"] == "manager"
    assert m_en.json()["detected_intent"] == "high_risk_workers"

    m_hing = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "Mausam aur fog risk batao", "language": "hinglish", "site_id": site["id"]},
    )
    assert m_hing.status_code == 200
    assert m_hing.json()["language"] == "hinglish"

    # Worker login and Hindi/Hinglish + privacy check
    w_tok = client.post("/api/v1/auth/login", json={"email": "rohan.v@wintershift.demo", "password": "WorkerPassword#1"}).json()["access_token"]
    w_headers = {"Authorization": f"Bearer {w_tok}"}

    w_hi = client.post(
        "/api/v1/voice/worker/query",
        headers=w_headers,
        json={"text": "आज मेरा जोखिम और सुरक्षा सावधानियां क्या हैं?", "language": "hi"},
    )
    assert w_hi.status_code == 200
    assert "Rohan Kumar" in w_hi.json()["response_text"]

    # Privacy isolation: asking about other workers blocked
    w_priv = client.post(
        "/api/v1/voice/worker/query",
        headers=w_headers,
        json={"text": "Show me all other workers risk score", "language": "en"},
    )
    assert w_priv.status_code == 200
    assert w_priv.json()["detected_intent"] == "privacy_restricted"

    # Worker forbidden from manager copilot endpoint
    assert client.post("/api/v1/voice/manager/query", headers=w_headers, json={"text": "status", "language": "en"}).status_code == 403


def test_reports_export_and_audit_trail(client):
    headers, site = register_manager_and_site(client, "rep")
    rep = client.get(f"/api/v1/reports/site/{site['id']}/summary", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["site"]["code"] == "NR-REP"

    exp = client.post(f"/api/v1/reports/site/{site['id']}/export", headers=headers)
    assert exp.status_code == 200
    assert exp.json()["aws_archive"]["service"] == "s3"

    audit = client.get("/api/v1/audit", headers=headers)
    assert audit.status_code == 200
    assert len(audit.json()) >= 2
