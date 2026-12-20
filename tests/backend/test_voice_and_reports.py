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


def test_two_way_worker_manager_loop_and_message_clearing(client):
    headers, site = register_manager_and_site(client, "loop")

    client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "L-1",
            "full_name": "Rohan Loop",
            "email": "rohan.loop@wintershift.demo",
            "password": "WorkerPassword#1",
        },
    )
    w_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "rohan.loop@wintershift.demo", "password": "WorkerPassword#1"},
    ).json()["access_token"]
    w_headers = {"Authorization": f"Bearer {w_tok}"}

    # Worker /auth/me exposes manager name
    me = client.get("/api/v1/auth/me", headers=w_headers)
    assert me.status_code == 200
    assert me.json()["manager_name"] == "Manager loop"

    # Worker requests assistance
    help_res = client.post(
        "/api/v1/alerts/supervisor-assistance",
        headers=w_headers,
        params={"site_id": site["id"], "note": "Need dry gloves"},
    )
    assert help_res.status_code == 200
    alert_id = help_res.json()["alert_id"]

    # Manager replies to worker request
    reply_res = client.post(
        f"/api/v1/alerts/{alert_id}/respond",
        headers=headers,
        json={"response": "Bringing dry gloves in 5 mins.", "acknowledge": True},
    )
    assert reply_res.status_code == 200
    assert reply_res.json()["manager_response"] == "Bringing dry gloves in 5 mins."

    # Worker sees manager reply in Important Messages and can acknowledge + clear old messages
    w_alerts = client.get("/api/v1/alerts", headers=w_headers).json()
    assert any("Bringing dry gloves" in a["message"] for a in w_alerts)
    reply_alert_id = next(a["id"] for a in w_alerts if "Bringing dry gloves" in a["message"])

    assert client.post(f"/api/v1/alerts/{reply_alert_id}/acknowledge", headers=w_headers).status_code == 200
    clear_res = client.post("/api/v1/alerts/clear-old", headers=w_headers)
    assert clear_res.status_code == 200
    assert clear_res.json()["cleared_alerts"] >= 1

    remaining = client.get("/api/v1/alerts", headers=w_headers).json()
    assert all(a["id"] != reply_alert_id for a in remaining)


def test_intelligent_voice_entity_qa_memory_and_actions(client):
    headers, site = register_manager_and_site(client, "vai")
    client.post(f"/api/v1/weather/site/{site['id']}/simulate", headers=headers, json={"scenario": "dense_fog"})

    # Seed two distinct workers
    w1 = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "VA-1",
            "full_name": "Rohan Sharma",
            "email": "rohan.va@wintershift.demo",
            "password": "WorkerPassword#1",
            "cold_tolerance_level": "high",
        },
    ).json()
    w2 = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "VA-2",
            "full_name": "Kabir Verma",
            "cold_tolerance_level": "low",
        },
    ).json()
    client.patch(f"/api/v1/workers/{w2['id']}", headers=headers, json={"ppe_compliance_status": "missing_ppe"})

    # 1. Customized entity Q&A: different answers for different workers
    q_rohan = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "How is Rohan doing?", "language": "en", "site_id": site["id"]},
    ).json()
    q_kabir = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "How is Kabir doing?", "language": "en", "site_id": site["id"]},
    ).json()
    assert "Rohan Sharma" in q_rohan["response_text"]
    assert "Kabir Verma" in q_kabir["response_text"]
    assert q_rohan["response_text"] != q_kabir["response_text"]

    # 2. Multi-turn pronoun follow-up resolves to Kabir
    q_his = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "What about his PPE?", "language": "en", "site_id": site["id"]},
    ).json()
    assert "Kabir Verma" in q_his["response_text"]
    assert "missing" in q_his["response_text"].lower()

    # 3. Manager slot-filling: add worker missing name asks for details
    add_incomplete = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "Add a new worker", "language": "en", "site_id": site["id"]},
    ).json()
    assert add_incomplete["pending_action"] is None
    assert "name" in add_incomplete["response_text"].lower()

    # 4. Manager add worker with details -> pending action -> confirm via voice ("Yes, confirm")
    add_priya = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={
            "text": "Add worker Priya Sharma, skill crane rigging, high cold tolerance",
            "language": "en",
            "site_id": site["id"],
        },
    ).json()
    assert add_priya["pending_action"] is not None
    assert add_priya["pending_action"]["action_type"] == "create_worker"
    priya_action_id = add_priya["pending_action"]["id"]

    # Worker MUST be forbidden (403) from confirming a manager action
    w_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "rohan.va@wintershift.demo", "password": "WorkerPassword#1"},
    ).json()["access_token"]
    w_headers = {"Authorization": f"Bearer {w_tok}"}
    assert client.post("/api/v1/voice/actions/confirm", headers=w_headers, json={"action_id": priya_action_id}).status_code == 403

    # Manager confirms via conversational voice reply
    confirm_priya = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "Yes, confirm", "language": "en", "site_id": site["id"]},
    ).json()
    assert confirm_priya["executed_action"] is not None
    workers_now = client.get(f"/api/v1/workers?site_id={site['id']}", headers=headers).json()
    assert any(w["full_name"] == "Priya Sharma" for w in workers_now)

    # 5. Manager sends message to Rohan via voice -> confirm via endpoint -> Rohan sees it!
    msg_req = client.post(
        "/api/v1/voice/manager/query",
        headers=headers,
        json={"text": "Message Rohan to take a 15-minute warm break", "language": "en", "site_id": site["id"]},
    ).json()
    assert msg_req["pending_action"]["action_type"] == "send_worker_message"
    msg_done = client.post(
        "/api/v1/voice/actions/confirm",
        headers=headers,
        json={"action_id": msg_req["pending_action"]["id"]},
    )
    assert msg_done.status_code == 200
    rohan_msgs = client.get("/api/v1/alerts", headers=w_headers).json()
    assert any("15-minute warm break" in m["message"].lower() for m in rohan_msgs)

    # 6. Worker broadcasts cannot happen, but personal help request & break logging work!
    w_help = client.post(
        "/api/v1/voice/worker/query",
        headers=w_headers,
        json={"text": "Tell my manager my gloves are wet and I need help", "language": "en"},
    ).json()
    assert w_help["pending_action"]["action_type"] == "request_help"
    assert client.post("/api/v1/voice/actions/confirm", headers=w_headers, json={"action_id": w_help["pending_action"]["id"]}).status_code == 200

    w_break = client.post(
        "/api/v1/voice/worker/query",
        headers=w_headers,
        json={"text": "Log a 15-minute warm break", "language": "en"},
    ).json()
    assert w_break["pending_action"]["action_type"] == "log_break"
    assert client.post("/api/v1/voice/actions/confirm", headers=w_headers, json={"action_id": w_break["pending_action"]["id"]}).status_code == 200

    # Verify audit log recorded voice actions
    audits = client.get("/api/v1/audit", headers=headers).json()
    actions = {a["action"] for a in audits}
    assert "VOICE_WORKER_CREATED" in actions
    assert "VOICE_MESSAGE_SENT" in actions
    assert "VOICE_HELP_REQUESTED" in actions
    assert "VOICE_BREAK_LOGGED" in actions
