import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.engines.risk.deterministic import assess_site_risk, assess_worker_risk
from app.models.domain import (
    Alert,
    Incident,
    ProtectionEvent,
    Schedule,
    ScheduleAssignment,
    Site,
    Task,
    User,
    VoiceInteraction,
    WeatherRecord,
    Worker,
)
from app.services.weather_service import get_latest_site_weather
from app.voice_assistant.actions import (
    cancel_pending_action,
    create_pending_action,
    execute_pending_action,
    get_latest_pending_action,
)
from app.voice_assistant.llm_engine import try_llm_reply

DISCLAIMER_MAP = {
    "en": "FrostIQ live safety assistant. Confirm urgent stops with your site lead.",
    "hi": "FrostIQ लाइव सुरक्षा सहायक। गंभीर स्थिति में अपने साइट प्रमुख से पुष्टि करें।",
    "hinglish": "FrostIQ live safety assistant. Urgent situation mein apne site lead se confirm karein.",
}

SKILL_KEYWORDS = [
    ("crane rigging", "crane_rigging"),
    ("crane", "crane_rigging"),
    ("rigging", "crane_rigging"),
    ("concrete", "concrete_curing"),
    ("electrical", "electrical_heating"),
    ("heater", "electrical_heating"),
    ("heating", "electrical_heating"),
    ("heavy machinery", "heavy_machinery"),
    ("machinery", "heavy_machinery"),
    ("operator", "heavy_machinery"),
    ("snow", "snow_clearing"),
    ("deicing", "deicing_ops"),
    ("de-icing", "deicing_ops"),
    ("inspection", "site_inspection"),
    ("steel", "steel_erection"),
]

PPE_KEYWORDS = [
    ("glove", "cold_weather_gloves"),
    ("dastane", "cold_weather_gloves"),
    ("jacket", "insulated_thermal_jacket"),
    ("coat", "insulated_thermal_jacket"),
    ("boot", "slip_resistant_winter_boots"),
    ("shoe", "slip_resistant_winter_boots"),
    ("joota", "slip_resistant_winter_boots"),
    ("vest", "high_vis_vest"),
    ("helmet", "hard_hat_with_liner"),
    ("hard hat", "hard_hat_with_liner"),
]


def _fmt_hour_12(hour: int) -> str:
    h = int(hour) % 24
    period = "PM" if h >= 12 else "AM"
    h12 = h % 12 or 12
    return f"{h12}:00 {period}"


def _fmt_window(start_h: int, end_h: int) -> str:
    return f"{_fmt_hour_12(start_h)} – {_fmt_hour_12(end_h)}"


def _load_history(db: Session, user_id: int, copilot_role: str, limit: int = 8) -> List[VoiceInteraction]:
    rows = (
        db.query(VoiceInteraction)
        .filter(VoiceInteraction.user_id == user_id, VoiceInteraction.copilot_role == copilot_role)
        .order_by(desc(VoiceInteraction.created_at), desc(VoiceInteraction.id))
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def _is_confirm(text: str) -> bool:
    q = text.strip().lower().rstrip(".!")
    return q in {
        "yes", "yep", "yeah", "confirm", "send it", "do it", "go ahead", "ok", "okay", "sure",
        "haan", "ha", "haan ji", "haan bhej do", "bhej do", "kar do", "haan kar do", "theek hai", "proceed",
        "हाँ", "हां", "भेज दो", "कर दो",
    } or q.startswith(("yes,", "yes ", "haan ", "confirm "))


def _is_cancel(text: str) -> bool:
    q = text.strip().lower().rstrip(".!")
    return q in {
        "no", "nope", "cancel", "stop", "abort", "never mind", "nevermind", "skip",
        "nahi", "na", "mat karo", "mat bhejo", "ruko", "cancel karo", "नहीं", "मत करो",
    }


def _match_worker(text: str, workers: List[Worker]) -> Optional[Worker]:
    q = text.lower()
    # Full name match first
    for w in workers:
        if w.full_name.lower() in q:
            return w
    # First name word match (min 3 chars to avoid false positives)
    for w in workers:
        parts = [p.lower() for p in w.full_name.split() if len(p) >= 3]
        for p in parts:
            if re.search(rf"\b{re.escape(p)}\b", q):
                return w
    return None


def _last_mentioned_worker(history: List[VoiceInteraction], workers: List[Worker]) -> Optional[Worker]:
    by_id = {w.id: w for w in workers}
    for row in reversed(history):
        facts = row.grounded_facts_json or {}
        wid = facts.get("focused_worker_id")
        if wid and wid in by_id:
            return by_id[wid]
        hit = _match_worker(row.query_text, workers)
        if hit:
            return hit
    return None


def _has_pronoun_ref(text: str) -> bool:
    return bool(re.search(r"\b(him|her|his|their|he|she|uska|uski|unhe|unko|usse|usko)\b", text.lower()))


def _extract_skill(text: str) -> Optional[str]:
    q = text.lower()
    for phrase, code in SKILL_KEYWORDS:
        if phrase in q:
            return code
    m = re.search(r"skill\s*(?:is|:|=)?\s*([a-zA-Z_ ]{3,30})", q)
    if m:
        return m.group(1).strip().split(",")[0].strip().replace(" ", "_")
    return None


def _extract_tolerance(text: str) -> Optional[str]:
    q = text.lower()
    if any(k in q for k in ("high cold tolerance", "high tolerance", "tolerance high", "tolerance: high")):
        return "high"
    if any(k in q for k in ("low cold tolerance", "low tolerance", "tolerance low", "tolerance: low")):
        return "low"
    if any(k in q for k in ("standard cold tolerance", "standard tolerance", "medium tolerance")):
        return "standard"
    return None


def _extract_new_worker_name(text: str) -> Optional[str]:
    patterns = [
        r"(?:add|create|onboard|register)\s+(?:a\s+)?(?:new\s+)?worker\s+(?:named|called)?\s*([A-Za-z][A-Za-z .'-]{1,40})",
        r"(?:worker\s+(?:name|named)\s*(?:is|:)?\s*)([A-Za-z][A-Za-z .'-]{1,40})",
        r"(?:naya\s+worker\s+(?:add\s+karo\s+)?)([A-Za-z][A-Za-z .'-]{1,40})",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            raw = m.group(1).strip()
            raw = re.split(r"\s*(?:,|with|skill|role|cold|tolerance|at|who|aur|ka|ki)\b", raw, maxsplit=1, flags=re.IGNORECASE)[0].strip()
            if len(raw) >= 2 and raw.lower() not in ("a", "new", "named", "to", "for", "with"):
                return " ".join(w.capitalize() for w in raw.split())
    return None


def _extract_message_body(text: str, worker: Optional[Worker]) -> Optional[str]:
    # Explicit colon: "Send alert to all workers: black ice near ramp"
    if ":" in text:
        body = text.split(":", 1)[1].strip()
        if body:
            return body
    # Hinglish pattern: "Rohan ko bolo dry gloves pehen kar aaye"
    m_hi = re.search(r"\bko\s+(?:bolo|batado|bata\s+do|message\s+(?:karo|bhejo)|keh\s+do)\s+(?:ki\s+)?(.+)", text, flags=re.IGNORECASE)
    if m_hi:
        return m_hi.group(1).strip().rstrip(".")
    # English: "Message Rohan to take a 15-minute warm break" / "Tell Rohan that ..."
    if worker:
        first = re.escape(worker.full_name.split()[0])
        m = re.search(rf"\b{first}(?:\s+\w+)?\s+(?:to|that|saying)\s+(.+)", text, flags=re.IGNORECASE)
        if m:
            return m.group(1).strip().rstrip(".")
    m_all = re.search(r"\b(?:all\s+workers|everyone|team|crew|sabko)\s+(?:to|that|saying|-)\s*(.+)", text, flags=re.IGNORECASE)
    if m_all:
        return m_all.group(1).strip().rstrip(".")
    m_gen = re.search(r"\b(?:him|her|them)\s+(?:to|that|saying)\s+(.+)", text, flags=re.IGNORECASE)
    if m_gen:
        return m_gen.group(1).strip().rstrip(".")
    return None


def _extract_duration_min(text: str, default: int = 15) -> int:
    m = re.search(r"(\d{1,2})\s*(?:min|mins|minute|minutes|मिनट)", text.lower())
    if m:
        return max(5, min(60, int(m.group(1))))
    return default


def _weather_tip(weather: Optional[WeatherRecord], language: str) -> Tuple[str, str]:
    if not weather:
        return ("Weather isn't synced yet — refresh the Weather tab.", "Weather is not synced yet.")
    wc, wind, vis = weather.wind_chill_c, weather.wind_speed_kmh, weather.visibility_m
    if language == "hi":
        parts = []
        if wc <= -8:
            parts.append("तेज़ विंड चिल से हाथ-चेहरा जल्दी सुन्न हो सकता है, इसलिए छोटे रोटेशन और वार्मिंग ब्रेक रखें।")
        elif wc <= 0:
            parts.append("शून्य से नीचे विंड चिल है — इंसुलेटेड दस्ताने और गर्म पानी ज़रूरी हैं।")
        if vis < 400:
            parts.append("कम दृश्यता से फिसलन और मशीन का खतरा बढ़ता है — हाई-विज़िबिलिटी वेस्ट और लाइट चालू रखें।")
        if wind >= 30:
            parts.append("तेज़ हवा में ऊँचाई व क्रेन काम पर खास सावधानी रखें।")
        msg = " ".join(parts) or "अभी मौसम स्थिर है, फिर भी फिसलन वाले रास्तों पर ध्यान रखें।"
        return msg, msg
    if language == "hinglish":
        disp, spk = [], []
        if wc <= -8:
            disp.append("Wind chill kaafi tez hai, haath-chehra jaldi sunn ho sakta hai — short shifts aur warm breaks rakhein.")
            spk.append("विंड चिल काफ़ी तेज़ है, हाथ-चेहरा जल्दी सुन्न हो सकता है, शॉर्ट शिफ़्ट्स और वॉर्म ब्रेक्स रखें।")
        elif wc <= 0:
            disp.append("Zero ke neeche feel ho raha hai — insulated gloves aur garam paani zaroori rakhein.")
            spk.append("ज़ीरो के नीचे फ़ील हो रहा है — इंसुलेटेड दस्ताने और गरम पानी ज़रूरी रखें।")
        if vis < 400:
            disp.append("Visibility low hai — high-vis vest aur safety lights on rakhein.")
            spk.append("विज़िबिलिटी कम है — हाई विज़िबिलिटी वेस्ट और सेफ़्टी लाइट्स ऑन रखें।")
        if wind >= 30:
            disp.append("Tez hawa mein height aur crane work dhyan se karein.")
            spk.append("तेज़ हवा में हाइट और क्रेन वर्क ध्यान से करें।")
        if not disp:
            disp.append("Weather abhi steady hai, bas ice patches aur regular breaks par nazar rakhein.")
            spk.append("वेदर अभी स्टेडी है, बस आइस पैचेज़ और रेगुलर ब्रेक्स पर नज़र रखें।")
        return " ".join(disp), " ".join(spk)
    parts = []
    if wc <= -8:
        parts.append("Strong wind chill can numb skin fast, so keep outdoor blocks short and rotate into heated shelter.")
    elif wc <= 0:
        parts.append("Sub-zero wind chill cuts grip and focus — insulated gloves and warm hydration help most.")
    if vis < 400:
        parts.append("Low visibility raises slip and equipment risk, so keep high-vis gear and lighting beacons on.")
    if wind >= 30:
        parts.append("Gusty winds make elevated and crane lifts harder to control — watch outdoor tasks closely.")
    msg = " ".join(parts) or "Conditions look steady right now — still watch for frosted ramps and keep regular warm breaks."
    return msg, msg


def _record_interaction(
    db: Session,
    user: User,
    role: str,
    language: str,
    query_text: str,
    intent: str,
    response_text: str,
    facts: Dict[str, Any],
) -> None:
    db.add(
        VoiceInteraction(
            organization_id=user.organization_id,
            user_id=user.id,
            copilot_role=role,
            language=language,
            query_text=query_text,
            detected_intent=intent,
            response_text=response_text,
            grounded_facts_json=facts,
        )
    )
    db.commit()


def _site_leadership(db: Session, org_id: int) -> Tuple[Optional[str], Optional[str]]:
    users = db.query(User).options(joinedload(User.role)).filter(User.organization_id == org_id, User.is_active.is_(True)).order_by(User.id).all()
    mgr = next((u.full_name for u in users if u.role and u.role.name in ("manager", "admin")), None)
    sup = next((u.full_name for u in users if u.role and u.role.name == "supervisor"), None)
    return mgr, sup


def handle_manager_query(
    db: Session,
    user: User,
    text: str,
    language: str = "en",
    site_id: Optional[int] = None,
    session_id: Optional[str] = None,
    pending_action_id: Optional[str] = None,
) -> Dict[str, Any]:
    del session_id
    site_query = db.query(Site).filter(Site.organization_id == user.organization_id, Site.is_active.is_(True))
    site = site_query.filter(Site.id == site_id).first() if site_id else site_query.first()
    if not site:
        resp = "I don't see an active site yet. Add a work site in Sites & Tasks first."
        return {
            "copilot_role": "manager",
            "language": language,
            "detected_intent": "no_site",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {},
            "suggested_prompts": ["Go to Sites & Tasks to add a site."],
            "follow_up_questions": [],
            "engine_used": "smart_local",
            "disclaimer": DISCLAIMER_MAP[language],
        }

    history = _load_history(db, user.id, "manager", limit=8)
    pending_db = get_latest_pending_action(db, user, "manager", pending_action_id)

    # 1. Handle direct conversational confirmation / cancellation
    if pending_db and _is_confirm(text):
        executed = execute_pending_action(db, user, pending_db.id)
        resp = f"Done! {executed.get('message', pending_db.summary)}"
        _record_interaction(db, user, "manager", language, text, "action_confirmed", resp, {"executed_action": executed})
        return {
            "copilot_role": "manager",
            "language": language,
            "detected_intent": "action_confirmed",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {"executed_action": executed},
            "suggested_prompts": ["Who should I check on next?", "Show today's schedule"],
            "follow_up_questions": ["Who should I check on next?", "Send another message?"],
            "engine_used": "smart_local",
            "executed_action": executed,
            "disclaimer": DISCLAIMER_MAP[language],
        }

    if pending_db and _is_cancel(text):
        cancelled = cancel_pending_action(db, user, pending_db.id)
        resp = f"Cancelled: {cancelled['summary']}. What would you like to do instead?"
        _record_interaction(db, user, "manager", language, text, "action_cancelled", resp, {"cancelled_action": cancelled})
        return {
            "copilot_role": "manager",
            "language": language,
            "detected_intent": "action_cancelled",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {},
            "suggested_prompts": ["Check site status", "Generate best schedule"],
            "follow_up_questions": ["Check site status", "Generate best schedule"],
            "engine_used": "smart_local",
            "disclaimer": DISCLAIMER_MAP[language],
        }

    weather = get_latest_site_weather(db, site.id)
    forecasts = db.query(WeatherRecord).filter(WeatherRecord.site_id == site.id, WeatherRecord.is_forecast.is_(True)).order_by(WeatherRecord.forecast_horizon_hr).all()
    workers = db.query(Worker).options(joinedload(Worker.skills)).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
    tasks = db.query(Task).options(joinedload(Task.requirements)).filter(Task.site_id == site.id).all()
    latest_sched = (
        db.query(Schedule)
        .options(joinedload(Schedule.assignments))
        .filter(Schedule.site_id == site.id)
        .order_by(desc(Schedule.approved_at.isnot(None)), desc(Schedule.created_at))
        .first()
    )
    active_prot = db.query(ProtectionEvent).filter(ProtectionEvent.site_id == site.id, ProtectionEvent.status == "active").all()
    open_incidents = db.query(Incident).filter(Incident.site_id == site.id, Incident.status != "resolved").all()
    open_alerts = (
        db.query(Alert)
        .filter(Alert.site_id == site.id, Alert.target_role == "manager", Alert.is_acknowledged.is_(False), Alert.is_cleared.is_(False))
        .order_by(desc(Alert.created_at))
        .all()
    )

    org_cfg = user.organization.risk_config_json if user.organization else {}
    site_risk = assess_site_risk(weather, site.industry_type, org_cfg) if weather else {"score": 0, "risk_band": "low", "hazards": []}
    worker_risk_map = {
        w.id: assess_worker_risk(w, weather, site.industry_type, org_cfg)
        if weather
        else {"score": 0, "risk_band": "low", "hazards": []}
        for w in workers
    }

    # Optional LLM tool-calling engine when configured via .env
    llm_context = {
        "site_id": site.id,
        "site": site.name,
        "weather": {
            "temp_c": weather.temperature_c if weather else None,
            "feels_like_c": weather.wind_chill_c if weather else None,
            "wind_kmh": weather.wind_speed_kmh if weather else None,
            "visibility_m": weather.visibility_m if weather else None,
        },
        "site_risk": {"score": site_risk["score"], "band": site_risk["risk_band"]},
        "workers": [
            {
                "id": w.id,
                "name": w.full_name,
                "role": w.role_title,
                "ppe": w.ppe_compliance_status,
                "available": w.is_available_today,
                "exposure_min": w.current_exposure_min,
                "max_exposure_min": w.max_continuous_exposure_min,
                "risk_score": worker_risk_map[w.id]["score"],
                "skills": [s.skill_name for s in w.skills],
            }
            for w in workers
        ],
        "tasks": [{"id": t.id, "title": t.title, "exposure": t.outdoor_exposure_level, "paused": t.is_safety_restricted} for t in tasks],
        "open_alerts": [{"id": a.id, "title": a.title, "message": a.message} for a in open_alerts[:5]],
        "open_incidents": len(open_incidents),
    }
    llm_history: List[Dict[str, str]] = []
    for h in history[-4:]:
        llm_history.append({"role": "user", "text": h.query_text})
        llm_history.append({"role": "assistant", "text": h.response_text})
    llm_res = try_llm_reply("manager", language, text, llm_history, llm_context)
    if llm_res:
        pa = None
        if isinstance(llm_res.get("pending_action"), dict) and llm_res["pending_action"].get("action_type"):
            p_raw = llm_res["pending_action"]
            pa = create_pending_action(
                db, user, site.id, "manager", p_raw["action_type"], p_raw.get("summary", p_raw["action_type"]), p_raw.get("payload") or {}
            )
        resp = llm_res["response_text"]
        spk = llm_res.get("speech_text") or resp
        fups = llm_res.get("follow_up_questions") or []
        det_intent = llm_res.get("detected_intent") or "llm_response"
        _record_interaction(db, user, "manager", language, text, det_intent, resp, {"site": site.name})
        return {
            "copilot_role": "manager",
            "language": language,
            "detected_intent": det_intent,
            "response_text": resp,
            "speech_text": spk,
            "grounded_facts": {"site": site.name, "site_risk_score": site_risk["score"]},
            "suggested_prompts": fups,
            "follow_up_questions": fups,
            "engine_used": llm_res["engine_used"],
            "pending_action": pa,
            "disclaimer": DISCLAIMER_MAP[language],
        }

    # --- Smart Local Entity-Extracting & Slot-Filling Engine ---
    q = text.lower()
    mentioned_worker = _match_worker(text, workers)
    if not mentioned_worker and _has_pronoun_ref(text):
        mentioned_worker = _last_mentioned_worker(history, workers)

    w_tip, w_tip_spk = _weather_tip(weather, language)
    facts: Dict[str, Any] = {
        "site": site.name,
        "site_risk_score": site_risk["score"],
        "site_risk_band": site_risk["risk_band"],
        "temperature_c": weather.temperature_c if weather else None,
        "wind_chill_c": weather.wind_chill_c if weather else None,
        "visibility_m": weather.visibility_m if weather else None,
        "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
        "open_alerts": len(open_alerts),
        "open_incidents": len(open_incidents),
    }
    if mentioned_worker:
        facts["focused_worker_id"] = mentioned_worker.id
        facts["focused_worker_name"] = mentioned_worker.full_name

    pending_action: Optional[Dict[str, Any]] = None
    follow_ups: List[str] = []
    intent = "workforce_status"
    resp = ""
    spk = ""

    # ACTION 1: Add Worker (with slot-filling)
    if any(k in q for k in ("add worker", "add a worker", "new worker", "create worker", "onboard worker", "naya worker")):
        intent = "create_worker"
        w_name = _extract_new_worker_name(text)
        skill = _extract_skill(text)
        tol = _extract_tolerance(text) or "standard"
        if not w_name:
            resp = (
                "I can add a new worker right away. What's their full name and main skill? (For example: 'Add worker Priya Sharma, skill crane rigging, high cold tolerance')"
                if language == "en"
                else "Main naya worker add kar sakta hoon. Unka full name aur main skill bataiye — jaise 'Add worker Priya Sharma, skill crane rigging'."
            )
            spk = "कृपया नए वर्कर का नाम और स्किल बताइए।" if language in ("hi", "hinglish") else resp
            follow_ups = ["Add worker Priya Sharma, skill crane rigging, high cold tolerance"]
        else:
            chosen_skill = skill or "general_winter_ops"
            payload = {
                "site_id": site.id,
                "full_name": w_name,
                "skill_name": chosen_skill,
                "cold_tolerance_level": tol,
                "role_title": chosen_skill.replace("_", " ").title() if skill else "Field Technician",
            }
            summary = f"Add worker {w_name} · {chosen_skill.replace('_', ' ')} · {tol} tolerance"
            pending_action = create_pending_action(db, user, site.id, "manager", "create_worker", summary, payload)
            skill_note = "" if skill else " I set skill to general winter ops for now."
            if language == "hinglish":
                resp = f"Ready to add {w_name} to {site.name} ({chosen_skill.replace('_', ' ')}, {tol} cold tolerance).{skill_note} Confirm karein?"
                spk = f"{w_name} को {site.name} में जोड़ने के लिए तैयार हूँ। कन्फ़र्म करें?"
            elif language == "hi":
                resp = f"मैं {w_name} को {site.name} में जोड़ने के लिए तैयार हूँ ({chosen_skill.replace('_', ' ')}, {tol} सहनशीलता)। क्या मैं इसकी पुष्टि करूँ?"
                spk = resp
            else:
                resp = f"I'm ready to add {w_name} to {site.name} with {chosen_skill.replace('_', ' ')} skill and {tol} cold tolerance.{skill_note} Tap Confirm or say 'yes'."
                spk = resp
            follow_ups = ["Yes, confirm", "Cancel"]

    # ACTION 2: Send message to a specific worker or broadcast
    elif any(k in q for k in ("message", "send alert", "broadcast", "notify", "tell ", "ko bolo", "bata do", "send message", "msg ")):
        intent = "send_worker_message"
        is_broadcast = any(k in q for k in ("all workers", "everyone", "whole crew", "entire crew", "all crew", "sabko", "team ko"))
        msg_body = _extract_message_body(text, mentioned_worker)
        if not is_broadcast and not mentioned_worker:
            resp = "Who should I send the message to — a specific worker (like Rohan or Meera), or all workers at this site?"
            spk = "यह मैसेज किसे भेजना है — किसी एक वर्कर को या पूरी टीम को?" if language in ("hi", "hinglish") else resp
            follow_ups = [f"Message {workers[0].full_name.split()[0]} to take a break" if workers else "Message all workers", "Send alert to all workers: watch for ice"]
        elif not msg_body:
            target = "all workers" if is_broadcast else mentioned_worker.full_name
            resp = f"What message should I send to {target}?"
            spk = f"{target} को क्या मैसेज भेजना है?" if language in ("hi", "hinglish") else resp
            follow_ups = [f"Message {'all workers' if is_broadcast else mentioned_worker.full_name.split()[0]}: take a 15-min warm break"]
        else:
            target_label = f"all workers at {site.name}" if is_broadcast else mentioned_worker.full_name
            payload = {
                "site_id": site.id,
                "worker_id": None if is_broadcast else mentioned_worker.id,
                "broadcast": is_broadcast,
                "title": f"Message from {user.full_name}",
                "message": msg_body,
                "severity": "high" if is_broadcast else "moderate",
            }
            summary = f"Send message to {target_label}: \"{msg_body[:90]}\""
            pending_action = create_pending_action(db, user, site.id, "manager", "send_worker_message", summary, payload)
            if language == "hinglish":
                resp = f"Ready hoon {target_label} ko bhejne ke liye: \"{msg_body}\". Confirm karein?"
                spk = f"{target_label} को यह मैसेज भेजने के लिए तैयार हूँ: {msg_body}। कन्फ़र्म करें?"
            elif language == "hi":
                resp = f"{target_label} को यह संदेश भेजने के लिए तैयार हूँ: \"{msg_body}\"। क्या भेज दूँ?"
                spk = resp
            else:
                resp = f"Ready to send to {target_label}: \"{msg_body}\". Tap Confirm or say 'send it'."
                spk = resp
            follow_ups = ["Yes, send it", "Cancel"]

    # ACTION 3: Update worker availability or PPE
    elif mentioned_worker and any(k in q for k in ("mark ", "set ", "verify ", "unavailable", "available", "off today", "gear verified", "ppe verified")):
        intent = "update_worker_status"
        payload: Dict[str, Any] = {"worker_id": mentioned_worker.id}
        parts = []
        if any(k in q for k in ("unavailable", "off today", "absent", "chutti")):
            payload["is_available_today"] = False
            parts.append("off today")
        elif "available" in q:
            payload["is_available_today"] = True
            parts.append("available today")
        if any(k in q for k in ("verify", "verified", "gear ok", "ppe ok", "complete")):
            payload["ppe_compliance_status"] = "verified"
            parts.append("gear verified")
        elif "missing" in q:
            payload["ppe_compliance_status"] = "missing_ppe"
            parts.append("missing gear")
        if not parts:
            resp = f"What would you like to update for {mentioned_worker.full_name} — mark them off today, available, or verify their gear?"
            spk = resp
            follow_ups = [f"Mark {mentioned_worker.full_name.split()[0]} off today", f"Verify {mentioned_worker.full_name.split()[0]}'s gear"]
        else:
            summary = f"Update {mentioned_worker.full_name}: {', '.join(parts)}"
            pending_action = create_pending_action(db, user, site.id, "manager", "update_worker_status", summary, payload)
            resp = f"Got it — ready to update {mentioned_worker.full_name} ({', '.join(parts)}). They'll get a note in Messages. Confirm?"
            spk = resp if language == "en" else f"{mentioned_worker.full_name} का स्टेटस अपडेट करने के लिए तैयार हूँ। कन्फ़र्म करें?"
            follow_ups = ["Yes, confirm", "Cancel"]

    # ACTION 4: Reply to latest urgent alert
    elif any(k in q for k in ("reply to", "respond to", "answer alert", "answer the help")):
        intent = "respond_to_alert"
        if not open_alerts:
            resp = "There are no unread alerts waiting for a reply right now."
            spk = resp
        else:
            top = open_alerts[0]
            body = text.split(":", 1)[1].strip() if ":" in text else "On the way — stay in the warm shelter."
            pending_action = create_pending_action(
                db, user, site.id, "manager", "respond_to_alert",
                f"Reply to '{top.title}': \"{body}\"",
                {"alert_id": top.id, "response": body},
            )
            resp = f"Ready to reply to '{top.title}' with: \"{body}\". Tap Confirm to send right back to the worker."
            spk = resp
            follow_ups = ["Yes, send it", "Cancel"]

    # ACTION 5: Generate smart schedule
    elif any(k in q for k in ("generate schedule", "build schedule", "make schedule", "re-optimize", "run schedule", "naya schedule")):
        intent = "generate_schedule"
        pending_action = create_pending_action(
            db, user, site.id, "manager", "generate_schedule",
            f"Generate best schedule for {site.name}",
            {"site_id": site.id},
        )
        resp = f"I can generate a fresh shift schedule for {site.name} balanced for safety and productivity. Confirm?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # ACTION 6: Run safety check
    elif any(k in q for k in ("run safety check", "evaluate safety", "check protection")):
        intent = "run_safety_check"
        pending_action = create_pending_action(
            db, user, site.id, "manager", "run_safety_check",
            f"Run live safety check for {site.name}",
            {"site_id": site.id},
        )
        resp = f"Ready to run a live safety check for {site.name} using current weather and crew gear. Confirm?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # ACTION 7: Log incident
    elif any(k in q for k in ("report ", "log incident", "black ice", "create incident")) and not any(k in q for k in ("status", "how many", "open incident")):
        intent = "create_incident"
        inc_type = "slip_ice" if any(k in q for k in ("ice", "slip", "barf")) else ("cold_stress" if "cold" in q else "hazard")
        sev = "critical" if any(k in q for k in ("critical", "urgent", "emergency")) else "high"
        clean_title = re.sub(r"^(?:report|log incident|create incident)\s*:?\s*", "", text, flags=re.IGNORECASE).strip() or "Site hazard reported"
        pending_action = create_pending_action(
            db, user, site.id, "manager", "create_incident",
            f"Log {sev} incident: {clean_title[:80]}",
            {"site_id": site.id, "incident_type": inc_type, "severity": sev, "title": clean_title[:120], "description": text},
        )
        resp = f"Ready to log a {sev} incident: \"{clean_title[:100]}\". Confirm to save it in Incidents?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # Q&A 1: Specific Worker Question (distinct, personalized, NOT canned!)
    elif mentioned_worker:
        w = mentioned_worker
        wr = worker_risk_map[w.id]
        rem = max(0, w.max_continuous_exposure_min - w.current_exposure_min)
        my_slots = []
        if latest_sched:
            for a in latest_sched.assignments:
                if a.worker_id == w.id and a.assignment_type == "task":
                    t = next((tk for tk in tasks if tk.id == a.task_id), None)
                    if t:
                        my_slots.append(f"{t.title} ({_fmt_window(a.start_hour, a.end_hour)})")
        skills_str = ", ".join(s.skill_name.replace("_", " ") for s in w.skills) or "general ops"
        if any(k in q for k in ("ppe", "gear", "glove", "jacket", "boot")):
            intent = "worker_gear_detail"
            resp = (
                f"{w.full_name}'s safety gear is currently '{w.ppe_compliance_status.replace('_', ' ')}'. "
                + ("They're cleared for outdoor work." if w.ppe_compliance_status == "verified" else "I'd recommend verifying their gear before sending them outside.")
            )
            spk = resp
        elif any(k in q for k in ("task", "schedule", "shift", "doing", "assigned", "work", "kaam")):
            intent = "worker_schedule_detail"
            slot_txt = "; ".join(my_slots) if my_slots else "no tasks assigned in the active plan yet"
            resp = f"{w.full_name} ({w.role_title}) has: {slot_txt}. Availability: {'available' if w.is_available_today else 'off today'}, gear: {w.ppe_compliance_status.replace('_', ' ')}."
            spk = resp
        else:
            intent = "worker_detail"
            reason = ", ".join(wr.get("hazards") or []) or "normal outdoor conditions"
            if language == "hinglish":
                resp = (
                    f"{w.full_name} ({w.role_title}) ka risk abhi {wr['score']}/100 ({wr['risk_band']}) hai — main reason: {reason}. "
                    f"Cold time: {w.current_exposure_min}/{w.max_continuous_exposure_min} min ({rem} min left), gear: {w.ppe_compliance_status.replace('_', ' ')}, skills: {skills_str}."
                )
                spk = f"{w.full_name} का रिस्क अभी {int(wr['score'])} है। कोल्ड टाइम {w.current_exposure_min} में से {w.max_continuous_exposure_min} मिनट है और गियर स्टेटस {w.ppe_compliance_status.replace('_', ' ')} है।"
            elif language == "hi":
                resp = (
                    f"{w.full_name} ({w.role_title}) का जोखिम अभी {wr['score']}/100 ({wr['risk_band']}) है। कारण: {reason}। "
                    f"ठंड में समय: {w.current_exposure_min}/{w.max_continuous_exposure_min} मिनट ({rem} मिनट बचे हैं), PPE: {w.ppe_compliance_status.replace('_', ' ')}।"
                )
                spk = resp
            else:
                resp = (
                    f"{w.full_name} ({w.role_title}) is at {wr['score']}/100 ({wr['risk_band']} risk), mainly due to {reason}. "
                    f"They have {rem} min left before their cold break ({w.current_exposure_min}/{w.max_continuous_exposure_min} min used), gear is '{w.ppe_compliance_status.replace('_', ' ')}', and skills include {skills_str}."
                )
                spk = resp
        first = w.full_name.split()[0]
        follow_ups = [f"What about {first}'s gear?", f"Message {first} to take a 15-min break", f"Mark {first} off today"]

    # Q&A 2: Specific Task or Time Window Question
    elif any(k in q for k in ("at 10", "at 8", "at 9", "at 11", "at 12", "at 1", "at 2", "crane", "concrete", "tunnel", "road", "deicing", "when is")):
        intent = "task_schedule_detail"
        matched_tasks = [t for t in tasks if any(word in t.title.lower() for word in re.findall(r"[a-z]{4,}", q) if word not in {"when", "what", "task", "working", "scheduled", "today", "that", "with"})]
        hour_match = re.search(r"\b(\d{1,2})\s*(am|pm)?\b", q)
        if hour_match and "at " in q:
            hr = int(hour_match.group(1))
            if hour_match.group(2) == "pm" and hr < 12:
                hr += 12
            if hour_match.group(2) is None and hr <= 6:
                hr += 12
            active_now = []
            if latest_sched:
                for a in latest_sched.assignments:
                    if a.worker_id and a.assignment_type == "task" and a.start_hour <= hr < a.end_hour:
                        w_obj = next((x for x in workers if x.id == a.worker_id), None)
                        t_obj = next((x for x in tasks if x.id == a.task_id), None)
                        if w_obj and t_obj:
                            active_now.append(f"{w_obj.full_name} on {t_obj.title}")
            resp = (
                f"At {_fmt_hour_12(hr)}, scheduled crew: {', '.join(active_now)}."
                if active_now
                else f"No tasks are scheduled at {_fmt_hour_12(hr)} in the current plan."
            )
            spk = resp
        elif matched_tasks:
            t = matched_tasks[0]
            slot = None
            if latest_sched:
                slot = next((a for a in latest_sched.assignments if a.task_id == t.id and a.assignment_type == "task"), None)
            if slot:
                w_obj = next((x for x in workers if x.id == slot.worker_id), None)
                resp = f"'{t.title}' is scheduled for {_fmt_window(slot.start_hour, slot.end_hour)} with {w_obj.full_name if w_obj else 'assigned crew'} ({t.outdoor_exposure_level} exposure)."
            else:
                resp = f"'{t.title}' isn't currently placed in a shift slot. {'It is paused for safety.' if t.is_safety_restricted else 'You can generate a fresh plan in Smart Schedule.'}"
            spk = resp
        else:
            resp = f"There are {len(tasks)} tasks at {site.name}. Ask about a specific task (like crane rigging or concrete) or an hour (like 'Who is working at 10 AM?')."
            spk = resp
        follow_ups = ["Who is working at 10 AM?", "Why did the schedule change?", "Generate best schedule"]

    # Q&A 3: Specific Weather Question (visibility / wind / forecast horizon)
    elif any(k in q for k in ("visibility", "fog", "kohra", "wind", "hawa", "forecast", "hours", "cold", "temp", "mausam", "weather")):
        intent = "weather_detail"
        if not weather:
            resp = "Weather hasn't synced yet — hit Refresh Live on the Weather tab."
            spk = resp
        elif "vis" in q or "fog" in q or "kohra" in q:
            vis_ok = weather.visibility_m >= 300
            resp = (
                f"Visibility at {site.name} is {weather.visibility_m:.0f} m — {'safe for normal movement' if vis_ok else 'low right now, so outdoor machinery and ramps need extra caution and beacons'}."
            )
            spk = resp
        elif "wind" in q or "hawa" in q:
            resp = f"Wind speed is {weather.wind_speed_kmh} km/h, making {weather.temperature_c}°C feel like {weather.wind_chill_c}°C. {w_tip}"
            spk = resp
        elif re.search(r"(\d+)\s*h", q) and forecasts:
            hr_target = int(re.search(r"(\d+)\s*h", q).group(1))
            closest = min(forecasts, key=lambda f: abs(f.forecast_horizon_hr - hr_target))
            resp = f"Around +{closest.forecast_horizon_hr}h from now, forecast is {closest.temperature_c}°C (feels like {closest.wind_chill_c}°C), wind {closest.wind_speed_kmh} km/h, visibility {closest.visibility_m:.0f} m."
            spk = resp
        else:
            if language == "hinglish":
                resp = f"{site.name} mein abhi {weather.temperature_c}°C hai (wind chill {weather.wind_chill_c}°C), wind {weather.wind_speed_kmh} km/h, visibility {weather.visibility_m:.0f}m. {w_tip}"
                spk = f"{site.name} में अभी {weather.temperature_c} डिग्री है, विंड चिल {weather.wind_chill_c} डिग्री है। {w_tip_spk}"
            elif language == "hi":
                resp = f"{site.name} पर तापमान {weather.temperature_c}°C (विंड चिल {weather.wind_chill_c}°C), हवा {weather.wind_speed_kmh} km/h, दृश्यता {weather.visibility_m:.0f}m है। {w_tip}"
                spk = resp
            else:
                resp = f"It's {weather.temperature_c}°C at {site.name} (feels like {weather.wind_chill_c}°C), wind {weather.wind_speed_kmh} km/h, visibility {weather.visibility_m:.0f} m. {w_tip}"
                spk = resp
        follow_ups = ["Is visibility safe right now?", "How cold will it be in 6 hours?", "Message all workers about the weather"]

    # Q&A 4: High-risk workers
    elif any(k in q for k in ("high risk", "highest risk", "who", "risky", "khatra", "check on", "kaun", "जोखिम")):
        intent = "high_risk_workers"
        ranked = sorted(workers, key=lambda w: worker_risk_map[w.id]["score"], reverse=True)
        high = [w for w in ranked if worker_risk_map[w.id]["score"] >= 45]
        if high:
            details = ", ".join(f"{w.full_name} ({int(worker_risk_map[w.id]['score'])})" for w in high[:3])
            top_w = high[0]
            why = ", ".join(worker_risk_map[top_w.id].get("hazards") or []) or "cold exposure"
            facts["focused_worker_id"] = top_w.id
            resp = f"Check on {details} first. For {top_w.full_name}, the main factor is {why} — consider verifying gear or offering a 15-min warm break."
            spk = resp if language == "en" else f"पहले {details} को चेक करें। मुख्य कारण {why} है।"
            follow_ups = [f"What about {top_w.full_name.split()[0]}'s gear?", f"Message {top_w.full_name.split()[0]} to take a break"]
        else:
            resp = f"All {len(workers)} crew members at {site.name} are in a safe range right now. Keep rotating warm breaks as usual."
            spk = resp
            follow_ups = ["How is the weather looking?", "Show today's schedule"]

    # Q&A 5: Schedule explanation
    elif any(k in q for k in ("schedule", "shift", "plan", "why")):
        intent = "schedule_explanation"
        if latest_sched:
            resp = latest_sched.explanation_summary
            spk = resp
            follow_ups = ["Who is working at 10 AM?", "Generate best schedule"]
        else:
            resp = "No schedule has been created yet. Say 'Generate best schedule' and I'll build one for you."
            spk = resp
            follow_ups = ["Generate best schedule"]

    # Q&A 6: Greeting
    elif any(k in q for k in ("hi", "hello", "hey", "namaste", "good morning")) and len(q.split()) <= 4:
        intent = "greeting"
        first = user.full_name.split()[0]
        resp = f"Hi {first}! Ask me about any worker, today's schedule, weather — or tell me to add a worker, message the crew, or run a safety check."
        spk = f"नमस्ते {first}! मुझसे किसी वर्कर, शेड्यूल या मौसम के बारे में पूछें।" if language in ("hi", "hinglish") else resp
        follow_ups = ["Who should I check on first?", "Add worker Priya Sharma, skill crane rigging", "Message all workers: watch for ice"]

    # Q&A 7: Clear fallback / status summary (ONLY when genuinely asking for overview)
    elif any(k in q for k in ("status", "summary", "overview", "alert", "incident", "protection", "hold", "paused", "restricted", "halat")):
        intent = "workforce_status"
        restricted = sum(1 for t in tasks if t.is_safety_restricted)
        resp = (
            f"{site.name}: risk {site_risk['score']}/100 ({site_risk['risk_band']}), {len(workers)} active workers, "
            f"{len(open_alerts)} unread alert(s), {len(open_incidents)} open incident(s), {restricted} paused task(s). {w_tip}"
        )
        spk = resp
        follow_ups = ["Who should I check on first?", "Reply to latest help request: on the way"]
    else:
        intent = "clarify"
        resp = (
            f"I want to give you an exact answer for \"{text.strip()}\". You can ask about a specific worker (e.g., 'How is Kabir doing?'), "
            "a time or task ('Who is working at 10 AM?'), weather details, or ask me to add a worker or send a crew message."
        )
        spk = resp
        follow_ups = [
            f"How is {workers[0].full_name.split()[0]} doing?" if workers else "Add worker Priya Sharma, skill crane rigging",
            "Message all workers: stay warm and check boots",
            "Is visibility safe right now?",
        ]

    _record_interaction(db, user, "manager", language, text, intent, resp, facts)
    return {
        "copilot_role": "manager",
        "language": language,
        "detected_intent": intent,
        "response_text": resp,
        "speech_text": spk or resp,
        "grounded_facts": facts,
        "suggested_prompts": follow_ups,
        "follow_up_questions": follow_ups,
        "engine_used": "smart_local",
        "pending_action": pending_action,
        "disclaimer": DISCLAIMER_MAP[language],
    }


def handle_worker_query(
    db: Session,
    user: User,
    text: str,
    language: str = "en",
    session_id: Optional[str] = None,
    pending_action_id: Optional[str] = None,
) -> Dict[str, Any]:
    del session_id
    worker = db.query(Worker).filter(Worker.user_id == user.id).first()
    if not worker:
        resp = "No worker profile is linked to this account yet. Please check with your manager."
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": "no_worker_profile",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {},
            "suggested_prompts": [],
            "follow_up_questions": [],
            "engine_used": "smart_local",
            "disclaimer": DISCLAIMER_MAP[language],
        }

    history = _load_history(db, user.id, "worker", limit=8)
    pending_db = get_latest_pending_action(db, user, "worker", pending_action_id)

    if pending_db and _is_confirm(text):
        executed = execute_pending_action(db, user, pending_db.id)
        resp = f"Done! {executed.get('message', pending_db.summary)}"
        _record_interaction(db, user, "worker", language, text, "action_confirmed", resp, {"executed_action": executed})
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": "action_confirmed",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {"executed_action": executed},
            "suggested_prompts": ["What are my tasks today?"],
            "follow_up_questions": ["What are my tasks today?", "Any cold-weather tips?"],
            "engine_used": "smart_local",
            "executed_action": executed,
            "disclaimer": DISCLAIMER_MAP[language],
        }

    if pending_db and _is_cancel(text):
        cancelled = cancel_pending_action(db, user, pending_db.id)
        resp = f"Cancelled: {cancelled['summary']}."
        _record_interaction(db, user, "worker", language, text, "action_cancelled", resp, {})
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": "action_cancelled",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {},
            "suggested_prompts": ["What are my tasks today?"],
            "follow_up_questions": ["What are my tasks today?"],
            "engine_used": "smart_local",
            "disclaimer": DISCLAIMER_MAP[language],
        }

    q = text.lower()
    # Hard privacy refusal BEFORE anything else
    if any(k in q for k in ("other worker", "colleague", "everyone", "all workers", "sabka", "dusre", "दूसरे")):
        resp = (
            "आपकी निजता की तरह हर साथी की जानकारी सुरक्षित है — मैं केवल आपके अपने काम, ब्रेक और सुरक्षा सुझाव ही साझा कर सकता हूँ।"
            if language == "hi"
            else "Har worker ki privacy ke liye main sirf aapke apne kaam, break aur safety tips share kar sakta hoon."
            if language == "hinglish"
            else "To protect everyone's privacy, I can only share your own tasks, gear, breaks, and safety tips."
        )
        _record_interaction(db, user, "worker", language, text, "privacy_restricted", resp, {})
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": "privacy_restricted",
            "response_text": resp,
            "speech_text": resp,
            "grounded_facts": {},
            "suggested_prompts": ["What are my tasks today?"],
            "follow_up_questions": ["What are my tasks today?", "How much cold time do I have left?"],
            "engine_used": "smart_local",
            "disclaimer": DISCLAIMER_MAP[language],
        }

    site = db.query(Site).filter(Site.id == worker.site_id).first()
    mgr_name, sup_name = _site_leadership(db, user.organization_id)
    lead_name = sup_name or mgr_name or "your manager"
    weather = get_latest_site_weather(db, worker.site_id)
    org_cfg = user.organization.risk_config_json if user.organization else {}
    w_risk = (
        assess_worker_risk(worker, weather, site.industry_type if site else "construction", org_cfg)
        if weather
        else {"score": 0.0, "risk_band": "low", "recommendations": []}
    )

    latest_sched = (
        db.query(Schedule)
        .filter(Schedule.site_id == worker.site_id, Schedule.status.in_(["approved", "draft"]))
        .order_by(desc(Schedule.approved_at.isnot(None)), desc(Schedule.created_at))
        .first()
    )
    my_tasks: List[str] = []
    my_breaks: List[str] = []
    if latest_sched:
        rows = (
            db.query(ScheduleAssignment)
            .filter(ScheduleAssignment.schedule_id == latest_sched.id, ScheduleAssignment.worker_id == worker.id)
            .order_by(ScheduleAssignment.start_hour)
            .all()
        )
        for a in rows:
            if a.assignment_type == "task" and a.task_id:
                t = db.query(Task).filter(Task.id == a.task_id).first()
                if t:
                    my_tasks.append(f"{t.title} ({_fmt_window(a.start_hour, a.end_hour)})")
            elif a.assignment_type == "warming_break":
                my_breaks.append(_fmt_window(a.start_hour, a.end_hour))

    first_name = worker.full_name.split()[0]
    w_tip, w_tip_spk = _weather_tip(weather, language)
    rem_min = max(0, worker.max_continuous_exposure_min - worker.current_exposure_min)

    facts: Dict[str, Any] = {
        "worker_name": worker.full_name,
        "manager": mgr_name or "",
        "site": site.name if site else "",
        "personal_risk_score": w_risk["score"],
        "personal_risk_band": w_risk["risk_band"],
        "ppe_compliance_status": worker.ppe_compliance_status,
        "remaining_cold_min": rem_min,
        "assigned_tasks": my_tasks,
    }

    # Optional Gemini / Bedrock / OpenAI for Worker Safety Assistant too!
    worker_ctx = {
        "worker_name": worker.full_name,
        "role": worker.role_title,
        "site_id": worker.site_id,
        "site_name": site.name if site else "",
        "manager_name": mgr_name or "",
        "supervisor_name": sup_name or "",
        "protection_mode_active": bool(site.protection_mode_active) if site else False,
        "weather": {
            "temp_c": weather.temperature_c if weather else None,
            "feels_like_c": weather.wind_chill_c if weather else None,
            "wind_kmh": weather.wind_speed_kmh if weather else None,
            "visibility_m": weather.visibility_m if weather else None,
        },
        "my_risk": {"score": w_risk["score"], "band": w_risk["risk_band"]},
        "gear_status": worker.ppe_compliance_status,
        "cold_exposure_min": worker.current_exposure_min,
        "max_continuous_exposure_min": worker.max_continuous_exposure_min,
        "remaining_cold_min": rem_min,
        "assigned_tasks": my_tasks,
        "warming_breaks": my_breaks,
    }
    w_llm_history: List[Dict[str, str]] = []
    for h in history[-4:]:
        w_llm_history.append({"role": "user", "text": h.query_text})
        w_llm_history.append({"role": "assistant", "text": h.response_text})
    w_llm_res = try_llm_reply("worker", language, text, w_llm_history, worker_ctx)
    if w_llm_res:
        pa = None
        if isinstance(w_llm_res.get("pending_action"), dict):
            p_raw = w_llm_res["pending_action"]
            if p_raw.get("action_type") in ("request_help", "log_break", "report_missing_ppe", "report_hazard"):
                pa = create_pending_action(
                    db, user, worker.site_id, "worker", p_raw["action_type"], p_raw.get("summary", p_raw["action_type"]), p_raw.get("payload") or {}
                )
        resp = w_llm_res["response_text"]
        spk = w_llm_res.get("speech_text") or resp
        fups = w_llm_res.get("follow_up_questions") or []
        det_intent = w_llm_res.get("detected_intent") or "llm_response"
        _record_interaction(db, user, "worker", language, text, det_intent, resp, facts)
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": det_intent,
            "response_text": resp,
            "speech_text": spk,
            "grounded_facts": facts,
            "suggested_prompts": fups,
            "follow_up_questions": fups,
            "engine_used": w_llm_res["engine_used"],
            "pending_action": pa,
            "disclaimer": DISCLAIMER_MAP[language],
        }

    pending_action: Optional[Dict[str, Any]] = None
    follow_ups: List[str] = []
    intent = "my_risk_precautions"
    resp = ""
    spk = ""

    # Worker Action 1: Call manager for help
    if any(k in q for k in ("tell my manager", "call manager", "need help", "request help", "madad", "help me", "call help", "sos")):
        intent = "request_help"
        pending_action = create_pending_action(
            db, user, worker.site_id, "worker", "request_help",
            f"Send urgent help request to {lead_name}",
            {"site_id": worker.site_id, "note": text.strip()},
        )
        resp = f"Stay safe, {first_name}. Ready to send an urgent alert with sound to {lead_name}: \"{text.strip()}\". Confirm?"
        spk = f"{first_name}, क्या मैं {lead_name} को तुरंत मदद का अलर्ट भेज दूँ?" if language in ("hi", "hinglish") else resp
        follow_ups = ["Yes, send it", "Cancel"]

    # Worker Action 2: Log warming or hydration break
    elif any(k in q for k in ("log break", "log a ", "take break", "warming break", "water break", "hydration break")) and any(k in q for k in ("log", "start", "record", "take")):
        intent = "log_break"
        dur = _extract_duration_min(text, 15)
        ltype = "hydration_break" if ("water" in q or "hydrat" in q) else "warming_break"
        pending_action = create_pending_action(
            db, user, worker.site_id, "worker", "log_break",
            f"Log {dur}-min {'water' if ltype == 'hydration_break' else 'warm-up'} break",
            {"duration_minutes": dur, "log_type": ltype},
        )
        resp = f"Ready to log a {dur}-minute {'water' if ltype == 'hydration_break' else 'warm-up'} break so your cold timer resets safely. Confirm?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # Worker Action 3: Report missing PPE
    elif any(k in q for k in ("report missing", "missing glove", "missing jacket", "missing boot", "missing helmet", "missing vest", "nahi hai")):
        intent = "report_missing_ppe"
        found_items = sorted({code for word, code in PPE_KEYWORDS if word in q}) or ["cold_weather_gloves"]
        nice = ", ".join(i.replace("_", " ") for i in found_items)
        pending_action = create_pending_action(
            db, user, worker.site_id, "worker", "report_missing_ppe",
            f"Report missing {nice}",
            {"missing_items": found_items},
        )
        resp = f"Ready to alert {lead_name} that you're missing {nice}. Outdoor duty will stay paused until you're covered. Confirm?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # Worker Action 4: Report hazard
    elif any(k in q for k in ("black ice", "slippery", "hazard", "unsafe ladder", "report ice", "report hazard")):
        intent = "report_hazard"
        inc_type = "slip_ice" if any(k in q for k in ("ice", "slip", "barf")) else "hazard"
        pending_action = create_pending_action(
            db, user, worker.site_id, "worker", "report_hazard",
            f"Report hazard: {text.strip()[:80]}",
            {"site_id": worker.site_id, "incident_type": inc_type, "severity": "high", "title": text.strip()[:100], "description": text.strip()},
        )
        resp = f"Thanks for catching that, {first_name}. Ready to report this hazard to {lead_name}: \"{text.strip()}\". Confirm?"
        spk = resp
        follow_ups = ["Yes, confirm", "Cancel"]

    # Worker Q&A: Manager name
    elif any(k in q for k in ("who is my manager", "manager name", "who is supervisor", "supervisor name", "mera manager")):
        intent = "manager_info"
        sup_part = f" Your site supervisor is {sup_name}." if sup_name else ""
        resp = f"Your manager is {mgr_name or 'your site lead'}.{sup_part} Tap 'Call Help' anytime you need them."
        spk = resp
        follow_ups = ["Call manager for help", "What are my tasks today?"]

    # Worker Q&A: Breaks & exposure
    elif any(k in q for k in ("break", "cold time", "exposure", "left", "warm", "rest")):
        intent = "my_breaks_exposure"
        b_txt = ", ".join(my_breaks) if my_breaks else "every 60 minutes in the warm shelter"
        resp = (
            f"You have about {rem_min} minutes left before your break ({worker.current_exposure_min}/{worker.max_continuous_exposure_min} min used), {first_name}. "
            f"Break time: {b_txt}. Stepping inside with warm water keeps your circulation healthy and stops numbness before it starts."
        )
        spk = resp if language == "en" else f"{first_name}, आपके पास ब्रेक से पहले {rem_min} मिनट बचे हैं। गरम शेल्टर में थोड़ा आराम और गरम पानी ज़रूर लें।"
        follow_ups = ["Log a 15-minute warm break", "What precautions should I take?"]

    # Worker Q&A: Tasks / schedule
    elif any(k in q for k in ("task", "schedule", "today", "shift", "kaam", "aaj", "time")):
        intent = "my_tasks_schedule"
        t_txt = "; ".join(my_tasks) if my_tasks else "no outdoor tasks assigned yet"
        resp = f"Here's your day, {first_name}: {t_txt}. Before stepping out, double-check your gloves and boots. {w_tip}"
        spk = resp if language == "en" else f"{first_name}, आज आपके काम हैं: {t_txt}। {w_tip_spk}"
        follow_ups = ["How much cold time do I have left?", "What precautions should I take?"]

    # Worker Q&A: Risk / precautions / weather
    else:
        intent = "my_risk_precautions"
        if language == "hi":
            resp = (
                f"{worker.full_name}, आज आपका सुरक्षा स्तर {w_risk['risk_band']} ({w_risk['score']}/100) है और बाहर {weather.temperature_c if weather else '--'}°C (हवा के साथ {weather.wind_chill_c if weather else '--'}°C) है। "
                f"{w_tip} बर्फ पर छोटे कदम रखें और सुन्नपन महसूस हो तो तुरंत {lead_name} को बताएं।"
            )
            spk = resp
        elif language == "hinglish":
            resp = (
                f"{worker.full_name}, aaj aapka safety level {w_risk['risk_band']} ({w_risk['score']}/100) hai aur bahar {weather.temperature_c if weather else '--'}°C (feels like {weather.wind_chill_c if weather else '--'}°C) hai. "
                f"{w_tip} Dry spare gloves saath rakhein aur haath-pair sunn lagein toh turant {lead_name} ko message karein."
            )
            spk = f"{worker.full_name}, आज आपका सेफ़्टी लेवल {w_risk['risk_band']} है। {w_tip_spk}"
        else:
            resp = (
                f"{worker.full_name}, your safety level today is {w_risk['risk_band']} ({w_risk['score']}/100), with {weather.temperature_c if weather else '--'}°C outside (feels like {weather.wind_chill_c if weather else '--'}°C). "
                f"{w_tip} Keep dry gloves handy, step carefully on frosted surfaces, and call {lead_name} if you feel numbness."
            )
            spk = resp
        follow_ups = ["Log a 15-minute warm break", "Tell my manager I need help", "Who is my manager?"]

    _record_interaction(db, user, "worker", language, text, intent, resp, facts)
    return {
        "copilot_role": "worker",
        "language": language,
        "detected_intent": intent,
        "response_text": resp,
        "speech_text": spk or resp,
        "grounded_facts": facts,
        "suggested_prompts": follow_ups,
        "follow_up_questions": follow_ups,
        "engine_used": "smart_local",
        "pending_action": pending_action,
        "disclaimer": DISCLAIMER_MAP[language],
    }
