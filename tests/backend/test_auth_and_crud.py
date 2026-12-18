from conftest import register_manager_and_site


def test_auth_login_refresh_and_tenant_isolation(client):
    headers_a, site_a = register_manager_and_site(client, "alpha")
    headers_b, site_b = register_manager_and_site(client, "beta")

    # Org A cannot view Org B site
    cross_get = client.get(f"/api/v1/sites/{site_b['id']}", headers=headers_a)
    assert cross_get.status_code == 404

    # Login and refresh flow
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "mgr_alpha@wintershift.demo", "password": "StrongPassword#1"},
    )
    assert login_res.status_code == 200
    refresh_token = login_res.json()["refresh_token"]
    ref_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert ref_res.status_code == 200
    assert ref_res.json()["user"]["email"] == "mgr_alpha@wintershift.demo"

    # Unauthenticated rejected
    assert client.get("/api/v1/sites").status_code == 401
    assert site_a["id"] != site_b["id"]


def test_worker_rbac_and_crud(client):
    headers, site = register_manager_and_site(client, "rbac")

    w_res = client.post(
        "/api/v1/workers",
        headers=headers,
        json={
            "site_id": site["id"],
            "employee_code": "W-01",
            "full_name": "Rohan Test",
            "email": "rohan@wintershift.demo",
            "password": "WorkerPassword#1",
            "skills": [{"skill_name": "crane_rigging", "certification_code": "CR-1", "verified": True}],
        },
    )
    assert w_res.status_code == 201
    worker = w_res.json()

    # Worker logs in
    w_login = client.post(
        "/api/v1/auth/login",
        json={"email": "rohan@wintershift.demo", "password": "WorkerPassword#1"},
    )
    assert w_login.status_code == 200
    w_headers = {"Authorization": f"Bearer {w_login.json()['access_token']}"}

    # Worker cannot create a site or retrain ML
    assert client.post("/api/v1/sites", headers=w_headers, json={"name": "X", "code": "X1", "city": "Leh", "latitude": 34.1, "longitude": 77.5}).status_code == 403
    assert client.post("/api/v1/ml/retrain", headers=w_headers).status_code == 403
    assert client.get(f"/api/v1/workers/{worker['id']}", headers=w_headers).status_code == 200
