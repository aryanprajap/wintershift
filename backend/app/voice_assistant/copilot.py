from typing import Any, Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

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

DISCLAIMER_MAP = {
    "en": "Prototype decision-support copilot grounded in WinterShift data. Follow site safety officers on critical stops.",
    "hi": "यह WinterShift डेटा पर आधारित प्रोटोटाइप निर्णय-सहायक है। गंभीर सुरक्षा स्थितियों में साइट सुरक्षा अधिकारी के निर्देशों का पालन करें।",
    "hinglish": "Yeh WinterShift live data par based prototype safety copilot hai. Critical situations mein site safety officer ke instructions follow karein.",
}


def _detect_manager_intent(text: str) -> str:
    q = text.lower()
    if any(k in q for k in ("why", "schedule", "optimiz", "change", "shift", "kyun", "badla", "क्यों", "शेड्यूल")):
        return "schedule_explanation"
    if any(k in q for k in ("high risk", "highest risk", "who", "worker", "risky", "khatra", "kaun", "जोखिम", "खतरा", "कौन")):
        return "high_risk_workers"
    if any(k in q for k in ("restrict", "protection", "stop", "blocked", "band", "रोक", "सुरक्षा मोड")):
        return "restricted_protection"
    if any(k in q for k in ("weather", "forecast", "cold", "fog", "wind", "mausam", "thandi", "kohra", "मौसम", "ठंड", "कोहरा")):
        return "site_weather_forecast"
    if any(k in q for k in ("incident", "alert", "hazard", "missing ppe", "khatre", "घटना", "अलर्ट")):
        return "incidents_alerts"
    if any(k in q for k in ("report", "summary", "overview", "status", "halat", "रिपोर्ट", "सारांश")):
        return "workforce_status"
    return "workforce_status"


def _detect_worker_intent(text: str, own_first_name: str) -> str:
    q = text.lower()
    # Guard against asking for another worker's private info
    if any(k in q for k in ("other worker", "colleague", "everyone", "all workers", "sabka", "dusre", "दूसरे")):
        return "privacy_restricted"
    if any(k in q for k in ("missing ppe", "no gloves", "report ppe", "glove", "helmet", "jacket", "दस्ताने", "ppe", "missing", "nahi hai")):
        return "ppe_guidance"
    if any(k in q for k in ("unsafe", "hazard", "help", "supervisor", "sos", "madad", "slippery", "ice", "सहायता", "मदद", "बर्फ")):
        return "report_assist"
    if any(k in q for k in ("protection", "stop work", "restricted", "क्यों रोका", "सुरक्षा मोड", "band")):
        return "protection_mode_status"
    if any(k in q for k in ("break", "warm", "rest", "exposure", "thak", "आराम", "ब्रेक", "गर्म")):
        return "my_breaks_exposure"
    if any(k in q for k in ("risk", "precaution", "safe", "weather", "mausam", "thandi", "सुरक्षा", "सावधानी", "जोखिम", "मौसम")):
        return "my_risk_precautions"
    if any(k in q for k in ("task", "schedule", "today", "shift", "kaam", "aaj", "कार्य", "आज", "काम")):
        return "my_tasks_schedule"
    return "my_tasks_schedule"


def handle_manager_query(
    db: Session,
    user: User,
    text: str,
    language: str = "en",
    site_id: Optional[int] = None,
) -> Dict[str, Any]:
    site_query = db.query(Site).filter(Site.organization_id == user.organization_id, Site.is_active.is_(True))
    site = site_query.filter(Site.id == site_id).first() if site_id else site_query.first()
    if not site:
        return {
            "copilot_role": "manager",
            "language": language,
            "detected_intent": "no_site",
            "response_text": "No active site found for your organization.",
            "speech_text": "No active site found.",
            "grounded_facts": {},
            "suggested_prompts": ["Create a construction site first."],
            "disclaimer": DISCLAIMER_MAP[language],
        }

    weather = get_latest_site_weather(db, site.id)
    workers = db.query(Worker).filter(Worker.site_id == site.id, Worker.is_active.is_(True)).all()
    tasks = db.query(Task).filter(Task.site_id == site.id).all()
    latest_sched = (
        db.query(Schedule).filter(Schedule.site_id == site.id).order_by(desc(Schedule.created_at)).first()
    )
    active_prot = (
        db.query(ProtectionEvent)
        .filter(ProtectionEvent.site_id == site.id, ProtectionEvent.status == "active")
        .all()
    )
    open_incidents = (
        db.query(Incident).filter(Incident.site_id == site.id, Incident.status != "resolved").all()
    )
    open_alerts = (
        db.query(Alert).filter(Alert.site_id == site.id, Alert.is_acknowledged.is_(False)).all()
    )

    intent = _detect_manager_intent(text)
    org_cfg = user.organization.risk_config_json if user.organization else {}
    site_risk = assess_site_risk(weather, site.industry_type, org_cfg) if weather else {"score": 0, "risk_band": "low", "hazards": []}

    worker_risks = []
    if weather:
        for w in workers:
            wr = assess_worker_risk(w, weather, site.industry_type, org_cfg)
            worker_risks.append((w, wr["score"], wr["risk_band"], wr["hazards"]))
        worker_risks.sort(key=lambda x: x[1], reverse=True)

    high_risk_names = [f"{w.full_name} ({sc} - {band})" for w, sc, band, _ in worker_risks if sc >= 50]
    restricted_tasks = [t.title for t in tasks if t.is_safety_restricted]

    facts: Dict[str, Any] = {
        "site": site.name,
        "site_risk_score": site_risk["score"],
        "site_risk_band": site_risk["risk_band"],
        "weather_source": weather.data_source if weather else "none",
        "temperature_c": weather.temperature_c if weather else None,
        "wind_chill_c": weather.wind_chill_c if weather else None,
        "visibility_m": weather.visibility_m if weather else None,
        "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
        "protection_mode_active": site.protection_mode_active,
        "high_risk_workers": high_risk_names,
        "restricted_tasks": restricted_tasks,
        "open_incidents": len(open_incidents),
        "unacknowledged_alerts": len(open_alerts),
    }

    if intent == "schedule_explanation":
        if latest_sched:
            facts["schedule_status"] = latest_sched.status
            facts["solver_status"] = latest_sched.solver_status
            facts["risk_reduction_pct"] = latest_sched.risk_reduction_pct
            if language == "hi":
                resp = (
                    f"{site.name} के लिए नवीनतम शेड्यूल ({latest_sched.solver_status}) ने औसत जोखिम को "
                    f"{latest_sched.baseline_avg_risk} से घटाकर {latest_sched.optimized_avg_risk} "
                    f"({latest_sched.risk_reduction_pct}% कमी) किया है। {latest_sched.explanation_summary}"
                )
            elif language == "hinglish":
                resp = (
                    f"{site.name} ke latest schedule ({latest_sched.solver_status}) ne average risk ko "
                    f"{latest_sched.baseline_avg_risk} se kam karke {latest_sched.optimized_avg_risk} "
                    f"({latest_sched.risk_reduction_pct}% reduction) kar diya hai. {latest_sched.explanation_summary}"
                )
            else:
                resp = (
                    f"Latest schedule for {site.name} ({latest_sched.solver_status}, status: {latest_sched.status}) "
                    f"reduced average risk from {latest_sched.baseline_avg_risk} to {latest_sched.optimized_avg_risk} "
                    f"({latest_sched.risk_reduction_pct}% reduction). {latest_sched.explanation_summary}"
                )
        else:
            resp = (
                "No optimization run exists yet for this site. Run OR-Tools optimization from the Optimization tab."
                if language == "en"
                else "Is site ke liye abhi koi optimization schedule nahi bana hai. Optimization page se solver run karein."
            )
    elif intent == "high_risk_workers":
        top_desc = ", ".join(high_risk_names[:4]) if high_risk_names else "None currently >= 50"
        if language == "hi":
            resp = f"{site.name} पर उच्च-जोखिम वाले कर्मचारी: {top_desc}। कुल सक्रिय कर्मचारी: {len(workers)}।"
        elif language == "hinglish":
            resp = f"{site.name} par high-risk workers hain: {top_desc}. Total active workers: {len(workers)}."
        else:
            resp = (
                f"At {site.name} (site risk {site_risk['score']}/100 - {site_risk['risk_band'].upper()}), "
                f"high-risk workers are: {top_desc}."
            )
    elif intent == "restricted_protection":
        r_list = ", ".join(restricted_tasks) if restricted_tasks else "none"
        if language == "hi":
            resp = (
                f"Protection Mode स्थिति: {'सक्रिय' if site.protection_mode_active else 'सामान्य'}। "
                f"प्रतिबंधित कार्य: {r_list}। सक्रिय सुरक्षा घटनाएँ: {len(active_prot)}।"
            )
        elif language == "hinglish":
            resp = (
                f"Protection Mode abhi {'ACTIVE' if site.protection_mode_active else 'inactive'} hai. "
                f"Restricted tasks: {r_list}. Active protection events: {len(active_prot)}."
            )
        else:
            resp = (
                f"Protection Mode at {site.name} is {'ACTIVE' if site.protection_mode_active else 'INACTIVE'} "
                f"with {len(active_prot)} active event(s). Restricted tasks: {r_list}."
            )
    elif intent == "site_weather_forecast":
        if weather:
            if language == "hi":
                resp = (
                    f"{site.name} मौसम ({weather.data_source}): तापमान {weather.temperature_c}°C, "
                    f"विंड चिल {weather.wind_chill_c}°C, हवा {weather.wind_speed_kmh} km/h, दृश्यता {weather.visibility_m} m।"
                )
            elif language == "hinglish":
                resp = (
                    f"{site.name} ka mausam ({weather.data_source}): Temp {weather.temperature_c}°C, "
                    f"wind chill {weather.wind_chill_c}°C, wind {weather.wind_speed_kmh} km/h, visibility {weather.visibility_m} m."
                )
            else:
                resp = (
                    f"Current weather at {site.name} [{weather.data_source.upper()}]: {weather.condition_summary}, "
                    f"Temp {weather.temperature_c}°C (wind chill {weather.wind_chill_c}°C), "
                    f"Wind {weather.wind_speed_kmh} km/h, Visibility {weather.visibility_m} m."
                )
        else:
            resp = "No weather record synced yet."
    elif intent == "incidents_alerts":
        if language == "hi":
            resp = f"{site.name} पर {len(open_incidents)} खुले इंसिडेंट और {len(open_alerts)} अन-स्वीकृत अलर्ट हैं।"
        elif language == "hinglish":
            resp = f"{site.name} par abhi {len(open_incidents)} open incidents aur {len(open_alerts)} unacknowledged alerts hain."
        else:
            resp = f"{site.name} has {len(open_incidents)} open incident(s) and {len(open_alerts)} unacknowledged alert(s)."
    else:
        if language == "hi":
            resp = (
                f"{site.name} सारांश: जोखिम स्कोर {site_risk['score']}/100 ({site_risk['risk_band']}), "
                f"{len(workers)} कर्मचारी, {len(restricted_tasks)} प्रतिबंधित कार्य, "
                f"Protection Mode {'सक्रिय' if site.protection_mode_active else 'सामान्य'}।"
            )
        elif language == "hinglish":
            resp = (
                f"{site.name} summary: Site risk {site_risk['score']}/100 ({site_risk['risk_band']}), "
                f"{len(workers)} workers, {len(restricted_tasks)} restricted tasks, "
                f"Protection Mode {'ACTIVE' if site.protection_mode_active else 'standby'}."
            )
        else:
            resp = (
                f"{site.name} status: Site risk {site_risk['score']}/100 ({site_risk['risk_band'].upper()}), "
                f"{len(workers)} active workers, {len(restricted_tasks)} restricted task(s), "
                f"{len(open_alerts)} unacknowledged alert(s), Protection Mode "
                f"{'ACTIVE' if site.protection_mode_active else 'STANDBY'}."
            )

    db.add(
        VoiceInteraction(
            organization_id=user.organization_id,
            user_id=user.id,
            copilot_role="manager",
            language=language,
            query_text=text,
            detected_intent=intent,
            response_text=resp,
            grounded_facts_json=facts,
        )
    )
    db.commit()

    return {
        "copilot_role": "manager",
        "language": language,
        "detected_intent": intent,
        "response_text": resp,
        "speech_text": resp,
        "grounded_facts": facts,
        "suggested_prompts": [
            "Who are the highest risk workers right now?",
            "Why did the schedule change?",
            "Which tasks are restricted by Protection Mode?",
            "Mausam aur site risk summary batao",
        ],
        "disclaimer": DISCLAIMER_MAP[language],
    }


def handle_worker_query(
    db: Session,
    user: User,
    text: str,
    language: str = "en",
) -> Dict[str, Any]:
    worker = db.query(Worker).filter(Worker.user_id == user.id).first()
    if not worker:
        return {
            "copilot_role": "worker",
            "language": language,
            "detected_intent": "no_worker_profile",
            "response_text": "No worker profile linked to this account.",
            "speech_text": "No worker profile linked.",
            "grounded_facts": {},
            "suggested_prompts": [],
            "disclaimer": DISCLAIMER_MAP[language],
        }

    site = db.query(Site).filter(Site.id == worker.site_id).first()
    weather = get_latest_site_weather(db, worker.site_id)
    org_cfg = user.organization.risk_config_json if user.organization else {}
    w_risk = (
        assess_worker_risk(worker, weather, site.industry_type if site else "construction", org_cfg)
        if weather
        else {"score": 0.0, "risk_band": "low", "recommendations": []}
    )

    latest_approved = (
        db.query(Schedule)
        .filter(Schedule.site_id == worker.site_id, Schedule.status.in_(["approved", "draft"]))
        .order_by(desc(Schedule.approved_at.isnot(None)), desc(Schedule.created_at))
        .first()
    )
    my_assignments: List[ScheduleAssignment] = []
    if latest_approved:
        my_assignments = (
            db.query(ScheduleAssignment)
            .filter(
                ScheduleAssignment.schedule_id == latest_approved.id,
                ScheduleAssignment.worker_id == worker.id,
            )
            .order_by(ScheduleAssignment.start_hour)
            .all()
        )

    task_titles = []
    break_slots = []
    for a in my_assignments:
        if a.assignment_type == "task" and a.task_id:
            t = db.query(Task).filter(Task.id == a.task_id).first()
            if t:
                task_titles.append(f"{t.title} ({a.start_hour:02d}:00-{a.end_hour:02d}:00)")
        elif a.assignment_type == "warming_break":
            break_slots.append(f"{a.start_hour:02d}:00-{a.end_hour:02d}:00")

    first_name = worker.full_name.split()[0].lower()
    intent = _detect_worker_intent(text, first_name)

    facts: Dict[str, Any] = {
        "worker_name": worker.full_name,
        "site": site.name if site else "",
        "personal_risk_score": w_risk["score"],
        "personal_risk_band": w_risk["risk_band"],
        "ppe_compliance_status": worker.ppe_compliance_status,
        "current_exposure_min": worker.current_exposure_min,
        "max_continuous_exposure_min": worker.max_continuous_exposure_min,
        "protection_restricted": worker.protection_restricted or (site.protection_mode_active if site else False),
        "assigned_tasks": task_titles,
        "warming_breaks": break_slots,
    }

    if intent == "privacy_restricted":
        if language == "hi":
            resp = "गोपनीयता सुरक्षा: आप केवल अपने स्वयं के कार्य, जोखिम और सुरक्षा विवरण देख सकते हैं।"
        elif language == "hinglish":
            resp = "Privacy policy ke hisaab se aap sirf apna personal risk, PPE aur shift schedule dekh sakte hain."
        else:
            resp = "For worker privacy, you can only access your own assigned tasks, personal risk score, PPE, and break details."
    elif intent == "ppe_guidance":
        if language == "hi":
            resp = (
                f"आपकी PPE स्थिति '{worker.ppe_compliance_status}' है। "
                "कृपया थर्मल जैकेट, इंसुलेटेड दस्ताने, और फिसलन-रोधी जूते पहनें। यदि कोई PPE गायब है, तो तुरंत 'Report Missing PPE' दबाएं।"
            )
        elif language == "hinglish":
            resp = (
                f"Aapka PPE status abhi '{worker.ppe_compliance_status}' hai. "
                "Thermal jacket, insulated gloves aur winter boots zaroor check karein. Koi item missing ho toh 'Report Missing PPE' use karein."
            )
        else:
            resp = (
                f"Your PPE status is '{worker.ppe_compliance_status}'. Required cold-weather gear includes "
                "insulated thermal jacket, cold-weather gloves, slip-resistant boots, and high-vis vest. "
                "Use 'Report Missing PPE' immediately if anything is missing or damaged."
            )
    elif intent == "report_assist":
        if language == "hi":
            resp = (
                "यदि स्थिति असुरक्षित है या मदद चाहिए, तो काम रोकें और गर्म सुरक्षित क्षेत्र में जाएं। "
                "नीचे 'Request Supervisor Assistance' या 'Report Hazard' बटन से तुरंत अलर्ट भेजें।"
            )
        elif language == "hinglish":
            resp = (
                "Agar kaam unsafe lag raha hai toh turant ruk jaayein aur warm shelter mein jaayein. "
                "Screen par 'Request Supervisor Assistance' ya 'Report Hazard' button dabakar supervisor ko alert bhejein."
            )
        else:
            resp = (
                "If conditions feel unsafe, pause work and move to a heated shelter. "
                "Tap 'Request Supervisor Assistance' or 'Report Hazard' to notify your supervisor immediately."
            )
    elif intent == "protection_mode_status":
        pm = site.protection_mode_active if site else False
        if language == "hi":
            resp = (
                f"Protection Mode स्थिति: {'सक्रिय' if pm else 'सामान्य'}। "
                "जब अत्यधिक ठंड, घना कोहरा, तेज हवा या PPE की कमी होती है, तो सुरक्षित रहने के लिए उच्च-जोखिम कार्य रोक दिए जाते हैं।"
            )
        elif language == "hinglish":
            resp = (
                f"Protection Mode abhi {'ACTIVE' if pm else 'normal'} hai. "
                "Jab zyada thand, kohra, tez hawa ya missing PPE hota hai, tab aapki safety ke liye risky outdoor kaam hold kar diya jata hai."
            )
        else:
            resp = (
                f"Protection Mode is currently {'ACTIVE' if pm else 'STANDBY'}. "
                "It automatically restricts hazardous outdoor assignments when extreme cold, dense fog, missing PPE, or exposure limits trigger."
            )
    elif intent == "my_breaks_exposure":
        rem = max(0, worker.max_continuous_exposure_min - worker.current_exposure_min)
        b_str = ", ".join(break_slots) if break_slots else "Every 60 mins in heated shelter"
        if language == "hi":
            resp = (
                f"आपका ठंड में कार्य समय {worker.current_exposure_min}/{worker.max_continuous_exposure_min} मिनट है। "
                f"अगला वार्मिंग ब्रेक: {b_str} ({worker.min_rest_minutes} मिनट आराम व गर्म पेय लें)।"
            )
        elif language == "hinglish":
            resp = (
                f"Aapka exposure abhi {worker.current_exposure_min}/{worker.max_continuous_exposure_min} mins hai ({rem} mins bache hain). "
                f"Warming break schedule: {b_str}. Kam se kam {worker.min_rest_minutes} min heated shelter mein rest aur pani lein."
            )
        else:
            resp = (
                f"Your cold exposure is {worker.current_exposure_min}/{worker.max_continuous_exposure_min} min "
                f"({rem} min remaining). Scheduled warming breaks: {b_str} (minimum {worker.min_rest_minutes} min with warm hydration)."
            )
    elif intent == "my_risk_precautions":
        recs = " ".join(w_risk["recommendations"][:2])
        if language == "hi":
            resp = (
                f"{worker.full_name}, आपका व्यक्तिगत जोखिम स्कोर {w_risk['score']}/100 ({w_risk['risk_band']}) है। "
                f"मौसम: {weather.temperature_c if weather else '--'}°C, विंड चिल {weather.wind_chill_c if weather else '--'}°C। "
                "सावधानियाँ: पूरे थर्मल PPE पहनें, 15 मिनट का वार्मिंग ब्रेक लें, और सुन्नपन होने पर तुरंत सुपरवाइजर को बताएं।"
            )
        elif language == "hinglish":
            resp = (
                f"{worker.full_name}, aapka personal risk score {w_risk['score']}/100 ({w_risk['risk_band']}) hai. "
                f"Mausam: {weather.temperature_c if weather else '--'}°C (wind chill {weather.wind_chill_c if weather else '--'}°C). "
                "Safety precautions: Thermal jacket aur insulated gloves zaroor pehnein, har ghante warming break lein, aur haath-pair sunn hone par supervisor ko turant batayein."
            )
        else:
            resp = (
                f"{worker.full_name}, your personal winter risk score is {w_risk['score']}/100 ({w_risk['risk_band'].upper()}). "
                f"Site temp is {weather.temperature_c if weather else '--'}°C (wind chill {weather.wind_chill_c if weather else '--'}°C). "
                f"Precautions: {recs}"
            )
    else:
        t_str = "; ".join(task_titles) if task_titles else "No active outdoor tasks assigned right now"
        if language == "hi":
            resp = f"आज के आपके कार्य: {t_str}। आपका व्यक्तिगत जोखिम स्कोर {w_risk['score']}/100 है।"
        elif language == "hinglish":
            resp = f"Aaj ke aapke assigned tasks: {t_str}. Aapka personal risk score {w_risk['score']}/100 hai."
        else:
            resp = f"Today's assigned schedule for {worker.full_name}: {t_str}. Personal risk score: {w_risk['score']}/100."

    db.add(
        VoiceInteraction(
            organization_id=user.organization_id,
            user_id=user.id,
            copilot_role="worker",
            language=language,
            query_text=text,
            detected_intent=intent,
            response_text=resp,
            grounded_facts_json=facts,
        )
    )
    db.commit()

    return {
        "copilot_role": "worker",
        "language": language,
        "detected_intent": intent,
        "response_text": resp,
        "speech_text": resp,
        "grounded_facts": facts,
        "suggested_prompts": [
            "What are my assigned tasks today?",
            "Aaj mera risk aur safety precautions kya hain?",
            "मेरे आज के कार्य और सुरक्षा नियम बताएं",
            "When is my next warming break?",
        ],
        "disclaimer": DISCLAIMER_MAP[language],
    }
