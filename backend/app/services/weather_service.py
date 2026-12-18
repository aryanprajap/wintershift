from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.domain import Site, WeatherRecord

logger = logging.getLogger(__name__)


WMO_WEATHER_CODES = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    61: "Light Rain",
    63: "Moderate Rain",
    65: "Heavy Freezing Rain",
    71: "Light Snowfall",
    73: "Moderate Snowfall",
    75: "Heavy Snowfall",
    77: "Snow Grains",
    85: "Snow Showers",
    86: "Heavy Snow Showers",
    95: "Winter Squall / Storm",
}


def compute_wind_chill_c(temp_c: float, wind_speed_kmh: float) -> float:
    """Standard North American/UK Met wind chill index valid for T <= 10C and wind > 4.8 km/h."""
    if temp_c <= 10.0 and wind_speed_kmh > 4.8:
        v_pow = wind_speed_kmh ** 0.16
        wc = 13.12 + 0.6215 * temp_c - 11.37 * v_pow + 0.3965 * temp_c * v_pow
        return round(wc, 1)
    return round(temp_c, 1)


def compute_ice_risk_index(
    temp_c: float,
    humidity_pct: float,
    precipitation_mm: float,
    snowfall_cm: float,
) -> float:
    """Compute a 0.0-1.0 surface ice/slippery condition index from weather telemetry."""
    score = 0.0
    if temp_c <= 0.0:
        score += 0.35
    elif temp_c <= 3.0:
        score += 0.15
    if snowfall_cm > 0.0:
        score += min(0.4, 0.2 + snowfall_cm * 0.05)
    if precipitation_mm > 0.0 and temp_c <= 2.5:
        score += min(0.35, 0.15 + precipitation_mm * 0.05)
    if humidity_pct >= 80.0 and temp_c <= 2.0:
        score += 0.15
    return round(min(1.0, score), 2)


def get_latest_site_weather(db: Session, site_id: int) -> Optional[WeatherRecord]:
    """Return latest current (non-forecast) weather record for a site."""
    return (
        db.query(WeatherRecord)
        .filter(WeatherRecord.site_id == site_id, WeatherRecord.is_forecast.is_(False))
        .order_by(desc(WeatherRecord.recorded_at), desc(WeatherRecord.id))
        .first()
    )


def is_weather_fresh(record: Optional[WeatherRecord]) -> bool:
    if not record:
        return False
    rec_at = record.recorded_at
    if rec_at.tzinfo is None:
        rec_at = rec_at.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - rec_at).total_seconds()
    return age <= settings.WEATHER_CACHE_TTL_SECONDS


async def sync_live_weather_for_site(db: Session, site: Site, force: bool = False) -> WeatherRecord:
    """Fetch live weather and 24h forecast from Open-Meteo; preserve simulation or fallback cleanly."""
    latest = get_latest_site_weather(db, site.id)
    if latest and latest.data_source == "simulated" and not force:
        return latest
    if latest and is_weather_fresh(latest) and not force and latest.data_source == "live":
        return latest

    params = {
        "latitude": site.latitude,
        "longitude": site.longitude,
        "current": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "precipitation,snowfall,weather_code,wind_speed_10m,visibility"
        ),
        "hourly": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "precipitation,snowfall,weather_code,wind_speed_10m,visibility"
        ),
        "forecast_days": 2,
        "timezone": "UTC",
    }

    try:
        async with httpx.AsyncClient(timeout=settings.WEATHER_TIMEOUT_SECONDS) as client:
            resp = await client.get(settings.WEATHER_BASE_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        current = payload.get("current", {})
        temp_c = float(current.get("temperature_2m", 0.0))
        feels_like_c = float(current.get("apparent_temperature", temp_c))
        wind_kmh = float(current.get("wind_speed_10m", 10.0))
        humidity = float(current.get("relative_humidity_2m", 70.0))
        visibility_m = float(current.get("visibility", 5000.0))
        precip_mm = float(current.get("precipitation", 0.0))
        snow_cm = float(current.get("snowfall", 0.0))
        code = int(current.get("weather_code", 2))

        current_rec = WeatherRecord(
            site_id=site.id,
            recorded_at=datetime.now(timezone.utc),
            temperature_c=round(temp_c, 1),
            feels_like_c=round(feels_like_c, 1),
            wind_chill_c=compute_wind_chill_c(temp_c, wind_kmh),
            wind_speed_kmh=round(wind_kmh, 1),
            humidity_pct=round(humidity, 1),
            visibility_m=round(visibility_m, 1),
            precipitation_mm=round(precip_mm, 2),
            snowfall_cm=round(snow_cm, 2),
            ice_risk_index=compute_ice_risk_index(temp_c, humidity, precip_mm, snow_cm),
            aqi=None,
            condition_summary=WMO_WEATHER_CODES.get(code, "Winter Conditions"),
            data_source="live",
            is_forecast=False,
            forecast_horizon_hr=0,
            raw_payload_json={"provider": "open_meteo", "current": current},
        )
        db.add(current_rec)

        # Refresh stored forecast horizon (next 24h in 3h steps)
        db.query(WeatherRecord).filter(
            WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(True)
        ).delete()

        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])
        app_temps = hourly.get("apparent_temperature", [])
        winds = hourly.get("wind_speed_10m", [])
        hums = hourly.get("relative_humidity_2m", [])
        vis_list = hourly.get("visibility", [])
        precips = hourly.get("precipitation", [])
        snows = hourly.get("snowfall", [])
        codes = hourly.get("weather_code", [])

        for idx in range(0, min(len(times), 24), 3):
            t_c = float(temps[idx]) if idx < len(temps) else temp_c
            w_kmh = float(winds[idx]) if idx < len(winds) else wind_kmh
            h_pct = float(hums[idx]) if idx < len(hums) else humidity
            v_m = float(vis_list[idx]) if idx < len(vis_list) else visibility_m
            p_mm = float(precips[idx]) if idx < len(precips) else precip_mm
            s_cm = float(snows[idx]) if idx < len(snows) else snow_cm
            f_c = float(app_temps[idx]) if idx < len(app_temps) else t_c
            w_code = int(codes[idx]) if idx < len(codes) else code
            db.add(
                WeatherRecord(
                    site_id=site.id,
                    recorded_at=datetime.now(timezone.utc) + timedelta(hours=idx),
                    temperature_c=round(t_c, 1),
                    feels_like_c=round(f_c, 1),
                    wind_chill_c=compute_wind_chill_c(t_c, w_kmh),
                    wind_speed_kmh=round(w_kmh, 1),
                    humidity_pct=round(h_pct, 1),
                    visibility_m=round(v_m, 1),
                    precipitation_mm=round(p_mm, 2),
                    snowfall_cm=round(s_cm, 2),
                    ice_risk_index=compute_ice_risk_index(t_c, h_pct, p_mm, s_cm),
                    aqi=None,
                    condition_summary=WMO_WEATHER_CODES.get(w_code, "Forecast Window"),
                    data_source="live",
                    is_forecast=True,
                    forecast_horizon_hr=idx,
                    raw_payload_json={"provider": "open_meteo", "hour_index": idx},
                )
            )
        db.commit()
        db.refresh(current_rec)
        return current_rec
    except Exception as exc:
        logger.warning("Open-Meteo live sync failed for site %s: %s", site.id, exc)
        if latest:
            # Mark cached copy explicitly if stale
            cached = WeatherRecord(
                site_id=site.id,
                recorded_at=datetime.now(timezone.utc),
                temperature_c=latest.temperature_c,
                feels_like_c=latest.feels_like_c,
                wind_chill_c=latest.wind_chill_c,
                wind_speed_kmh=latest.wind_speed_kmh,
                humidity_pct=latest.humidity_pct,
                visibility_m=latest.visibility_m,
                precipitation_mm=latest.precipitation_mm,
                snowfall_cm=latest.snowfall_cm,
                ice_risk_index=latest.ice_risk_index,
                aqi=latest.aqi,
                condition_summary=f"{latest.condition_summary} (Cached Fallback)",
                data_source="cached",
                is_forecast=False,
                forecast_horizon_hr=0,
                raw_payload_json={"fallback_reason": str(exc)},
            )
            db.add(cached)
            db.commit()
            db.refresh(cached)
            return cached

        demo = WeatherRecord(
            site_id=site.id,
            recorded_at=datetime.now(timezone.utc),
            temperature_c=-3.5,
            feels_like_c=-8.2,
            wind_chill_c=compute_wind_chill_c(-3.5, 22.0),
            wind_speed_kmh=22.0,
            humidity_pct=84.0,
            visibility_m=650.0,
            precipitation_mm=0.4,
            snowfall_cm=0.5,
            ice_risk_index=compute_ice_risk_index(-3.5, 84.0, 0.4, 0.5),
            aqi=68,
            condition_summary="Winter Mist & Sub-Zero Drift (Demo Fallback)",
            data_source="demo",
            is_forecast=False,
            forecast_horizon_hr=0,
            raw_payload_json={"fallback_reason": str(exc)},
        )
        db.add(demo)
        db.commit()
        db.refresh(demo)
        return demo


SIMULATED_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "extreme_cold": {
        "temperature_c": -16.5,
        "wind_speed_kmh": 28.0,
        "visibility_m": 900.0,
        "humidity_pct": 72.0,
        "snowfall_cm": 1.2,
        "precipitation_mm": 0.0,
        "condition_summary": "Simulated Arctic Cold Wave",
    },
    "dense_fog": {
        "temperature_c": -2.0,
        "wind_speed_kmh": 8.0,
        "visibility_m": 110.0,
        "humidity_pct": 97.0,
        "snowfall_cm": 0.0,
        "precipitation_mm": 0.2,
        "condition_summary": "Simulated Dense Freezing Fog",
    },
    "high_wind": {
        "temperature_c": -4.0,
        "wind_speed_kmh": 54.0,
        "visibility_m": 1400.0,
        "humidity_pct": 65.0,
        "snowfall_cm": 0.4,
        "precipitation_mm": 0.0,
        "condition_summary": "Simulated High-Altitude Gale",
    },
    "blizzard": {
        "temperature_c": -18.0,
        "wind_speed_kmh": 52.0,
        "visibility_m": 95.0,
        "humidity_pct": 94.0,
        "snowfall_cm": 8.5,
        "precipitation_mm": 2.4,
        "condition_summary": "Simulated Severe Blizzard & Whiteout",
    },
}


def inject_simulated_weather(
    db: Session,
    site: Site,
    scenario: str,
    overrides: Dict[str, Optional[float]],
) -> WeatherRecord:
    """Create an explicitly labeled simulated weather scenario for testing & hackathon demos."""
    base = dict(SIMULATED_SCENARIOS.get(scenario, SIMULATED_SCENARIOS["extreme_cold"]))
    for key, value in overrides.items():
        if value is not None:
            base[key] = float(value)

    temp_c = float(base["temperature_c"])
    wind_kmh = float(base["wind_speed_kmh"])
    humidity = float(base["humidity_pct"])
    visibility_m = float(base["visibility_m"])
    snow_cm = float(base["snowfall_cm"])
    precip_mm = float(base["precipitation_mm"])
    wc = compute_wind_chill_c(temp_c, wind_kmh)

    rec = WeatherRecord(
        site_id=site.id,
        recorded_at=datetime.now(timezone.utc),
        temperature_c=round(temp_c, 1),
        feels_like_c=wc,
        wind_chill_c=wc,
        wind_speed_kmh=round(wind_kmh, 1),
        humidity_pct=round(humidity, 1),
        visibility_m=round(visibility_m, 1),
        precipitation_mm=round(precip_mm, 2),
        snowfall_cm=round(snow_cm, 2),
        ice_risk_index=compute_ice_risk_index(temp_c, humidity, precip_mm, snow_cm),
        aqi=85,
        condition_summary=str(base.get("condition_summary", "Simulated Winter Deterioration")),
        data_source="simulated",
        is_forecast=False,
        forecast_horizon_hr=0,
        raw_payload_json={"scenario": scenario, "simulated": True},
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
