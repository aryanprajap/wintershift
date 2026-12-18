from unittest.mock import AsyncMock, patch
from conftest import register_manager_and_site
from app.engines.risk.deterministic import classify_risk_band
from app.services.weather_service import compute_wind_chill_c


def test_weather_fallback_when_api_unavailable_and_simulation(client):
    headers, site = register_manager_and_site(client, "wx")

    with patch("app.services.weather_service.httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = RuntimeError("Open-Meteo unreachable")
        w_res = client.get(f"/api/v1/weather/site/{site['id']}", headers=headers)
        assert w_res.status_code == 200
        body = w_res.json()
        assert body["data_source"] in ("demo", "cached")

    # Simulated extreme cold injection triggers Protection Mode
    sim = client.post(
        f"/api/v1/weather/site/{site['id']}/simulate",
        headers=headers,
        json={"scenario": "extreme_cold"},
    )
    assert sim.status_code == 200
    assert sim.json()["data_source"] == "simulated"
    assert sim.json()["protection_evaluation"]["protection_mode_active"] is True


def test_wind_chill_and_ml_pipeline_metrics(client):
    assert compute_wind_chill_c(-10.0, 30.0) < -10.0
    assert classify_risk_band(10) == "low"
    assert classify_risk_band(35) == "moderate"
    assert classify_risk_band(60) == "high"
    assert classify_risk_band(85) == "critical"

    headers, _ = register_manager_and_site(client, "ml")
    retrain = client.post("/api/v1/ml/retrain", headers=headers)
    assert retrain.status_code == 200
    model = retrain.json()["model"]
    assert model["sample_count"] >= 1000
    assert 0.5 <= model["f1_score"] <= 1.0
    assert 0.5 <= model["precision_score"] <= 1.0
    assert 0.5 <= model["recall_score"] <= 1.0
    assert len(model["confusion_matrix_json"]) == 4
