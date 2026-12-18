from conftest import register_manager_and_site


def test_safety_rules_block_unsafe_assignments_and_unauthorized_clearance(client):
    headers, site = register_manager_and_site(client, "saf")

    # Worker without required skill & later missing PPE
    w1 = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "S-1",
            "full_name": "Aman Singh",
            "email": "aman.s@wintershift.demo",
            "password": "WorkerPassword#1",
            "skills": [{"skill_name": "general_winter_ops", "certification_code": "G1", "verified": True}],
        },
    ).json()

    # Crane task requiring crane_rigging skill
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "site_id": site["id"],
            "title": "Tower Crane Hoist",
            "priority": 5,
            "estimated_duration_min": 120,
            "outdoor_exposure_level": "high",
            "machinery_involved": True,
            "requirements": {
                "required_skill": "crane_rigging",
                "min_visibility_m": 300,
                "max_wind_kmh": 35,
                "min_temp_c": -12,
                "required_ppe_json": ["insulated_thermal_jacket", "cold_weather_gloves"],
            },
        },
    )

    # Inject mild weather first -> still INFEASIBLE because worker lacks crane_rigging certification!
    client.post(
        f"/api/v1/weather/site/{site['id']}/simulate",
        headers=headers,
        json={"scenario": "custom", "temperature_c": 1.0, "wind_speed_kmh": 10.0, "visibility_m": 5000.0, "humidity_pct": 50.0, "snowfall_cm": 0.0, "precipitation_mm": 0.0},
    )
    opt_unqualified = client.post(f"/api/v1/optimization/site/{site['id']}/run", headers=headers, json={})
    assert opt_unqualified.status_code == 200
    assert opt_unqualified.json()["solver_status"] == "INFEASIBLE"

    # Now add an indoor task matching general_winter_ops -> feasible!
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "site_id": site["id"],
            "title": "Indoor Heater Maintenance",
            "priority": 4,
            "estimated_duration_min": 60,
            "outdoor_exposure_level": "indoor",
            "machinery_involved": False,
            "requirements": {"required_skill": "general_winter_ops", "min_visibility_m": 50, "max_wind_kmh": 70, "min_temp_c": -25},
        },
    )
    opt_ok = client.post(f"/api/v1/optimization/site/{site['id']}/run", headers=headers, json={})
    assert opt_ok.status_code == 200
    assert opt_ok.json()["solver_status"] in ("OPTIMAL", "FEASIBLE")

    # Approve schedule
    sched_id = opt_ok.json()["id"]
    app_res = client.post(f"/api/v1/schedules/{sched_id}/approve", headers=headers, json={"reason": "Safe"})
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    # Now inject extreme blizzard -> Protection Mode activates
    sim_blizz = client.post(f"/api/v1/weather/site/{site['id']}/simulate", headers=headers, json={"scenario": "blizzard"})
    assert sim_blizz.status_code == 200
    assert sim_blizz.json()["protection_evaluation"]["protection_mode_active"] is True

    events = client.get(f"/api/v1/protection/site/{site['id']}", headers=headers).json()
    assert len(events) >= 1
    ev_id = events[0]["id"]

    # Worker cannot clear protection event (403)
    w_tok = client.post("/api/v1/auth/login", json={"email": "aman.s@wintershift.demo", "password": "WorkerPassword#1"}).json()["access_token"]
    w_headers = {"Authorization": f"Bearer {w_tok}"}
    assert client.post(f"/api/v1/protection/events/{ev_id}/clear", headers=w_headers, json={"clearance_notes": "Bypass attempt"}).status_code == 403

    # Manager cannot clear while blizzard is still active (409 Conflict!)
    assert client.post(f"/api/v1/protection/events/{ev_id}/clear", headers=headers, json={"clearance_notes": "Clear anyway"}).status_code == 409

    # Missing PPE blocks outdoor task scheduling
    client.post("/api/v1/ppe/report-missing", headers=w_headers, json={"worker_id": w1["id"], "site_id": site["id"], "missing_items": ["cold_weather_gloves"]})
    w_updated = client.get(f"/api/v1/workers/{w1['id']}", headers=headers).json()
    assert w_updated["ppe_compliance_status"] == "missing_ppe"
    assert w_updated["protection_restricted"] is True


def test_exposure_limit_break_recovery_and_task_dependencies(client):
    headers, site = register_manager_and_site(client, "exp")

    w1 = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "EX-1",
            "full_name": "Karan Exposure",
            "email": "karan.ex@wintershift.demo",
            "password": "WorkerPassword#1",
            "max_continuous_exposure_min": 60,
            "skills": [{"skill_name": "general_winter_ops", "certification_code": "G1", "verified": True}],
        },
    ).json()

    parent = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "site_id": site["id"],
            "title": "Step 1 Snow Clear",
            "priority": 5,
            "estimated_duration_min": 60,
            "outdoor_exposure_level": "moderate",
            "requirements": {"required_skill": "general_winter_ops", "min_visibility_m": 150, "max_wind_kmh": 45, "min_temp_c": -15},
        },
    ).json()
    child = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "site_id": site["id"],
            "title": "Step 2 Grit Spread",
            "priority": 4,
            "estimated_duration_min": 60,
            "outdoor_exposure_level": "moderate",
            "depends_on_task_id": parent["id"],
            "requirements": {"required_skill": "general_winter_ops", "min_visibility_m": 150, "max_wind_kmh": 45, "min_temp_c": -15},
        },
    ).json()

    client.post(
        f"/api/v1/weather/site/{site['id']}/simulate",
        headers=headers,
        json={"scenario": "custom", "temperature_c": 1.0, "wind_speed_kmh": 10.0, "visibility_m": 5000.0, "humidity_pct": 55.0, "snowfall_cm": 0.0, "precipitation_mm": 0.0},
    )

    # Push worker to exposure limit -> outdoor tasks become infeasible until warming break!
    client.post(
        "/api/v1/exposure/log-break",
        headers=headers,
        json={"worker_id": w1["id"], "log_type": "exposure_increment", "duration_minutes": 65},
    )
    opt_exhausted = client.post(f"/api/v1/optimization/site/{site['id']}/run", headers=headers, json={}).json()
    assert opt_exhausted["solver_status"] == "INFEASIBLE"

    # Log 15m warming break -> resets exposure -> dependency order respected
    client.post(
        "/api/v1/exposure/log-break",
        headers=headers,
        json={"worker_id": w1["id"], "log_type": "warming_break", "duration_minutes": 15},
    )
    opt_rested = client.post(f"/api/v1/optimization/site/{site['id']}/run", headers=headers, json={}).json()
    assert opt_rested["solver_status"] in ("OPTIMAL", "FEASIBLE")
    task_assigns = {a["task_id"]: a for a in opt_rested["assignments"] if a["assignment_type"] == "task"}
    assert parent["id"] in task_assigns and child["id"] in task_assigns
    assert task_assigns[child["id"]]["start_hour"] >= task_assigns[parent["id"]]["end_hour"]
