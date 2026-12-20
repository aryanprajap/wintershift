import json
import logging
import os
from typing import Any, Dict, List, Optional
import boto3
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _active_provider() -> tuple[str, str]:
    """Return (provider_name, api_key) if configured."""
    if settings.ENABLE_BEDROCK_COPILOT and settings.BEDROCK_MODEL_ID:
        return "bedrock", ""
    provider = (settings.COPILOT_LLM_PROVIDER or "").strip().lower()
    api_key = (settings.COPILOT_API_KEY or os.environ.get("COPILOT_API_KEY", "")).strip()
    if provider == "gemini":
        api_key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if provider in ("openai", "gemini") and api_key:
        return provider, api_key
    return "", ""


def _build_system_prompt(role: str, language: str, context: Dict[str, Any]) -> str:
    lang_rule = {
        "en": "Respond naturally in warm, concise, human English.",
        "hi": "Respond naturally in warm, clear Hindi (Devanagari script).",
        "hinglish": (
            "Respond naturally in warm, everyday Roman Hinglish for response_text (no robotic translation). "
            "For speech_text, write the exact same reply in natural Devanagari Hindi script so Indian Hindi "
            "text-to-speech sounds authentically Indian and smooth."
        ),
    }.get(language, "Respond in English.")

    if role == "manager":
        role_rule = (
            "You are FrostIQ's intelligent Manager Assistant. Read the live site JSON context carefully and answer "
            "the manager's EXACT question naturally — never repeat boilerplate summaries unless asked for an overview. "
            "Give brief, practical reasoning and precautions when relevant. "
            "If the user asks to perform an action, return a pending_action object (or ask for missing required fields first!). "
            "Supported manager action_type values and payload keys:\n"
            "- create_worker: {site_id, full_name, skill_name, cold_tolerance_level ('low'|'standard'|'high'), role_title}\n"
            "- send_worker_message: {site_id, worker_id (null if broadcast), broadcast (bool), title, message, severity}\n"
            "- update_worker_status: {worker_id, is_available_today (optional bool), ppe_compliance_status (optional 'verified'|'missing_ppe'|'pending')}\n"
            "- respond_to_alert: {alert_id, response}\n"
            "- generate_schedule: {site_id}\n"
            "- run_safety_check: {site_id}\n"
            "- create_incident: {site_id, incident_type ('hazard'|'slip_ice'|'cold_stress'|'machinery'|'missing_ppe'), severity ('moderate'|'high'|'critical'), title, description}\n"
            "Never claim an action is already done — always propose it in pending_action so the manager confirms first. "
            "Use worker IDs, site_id, and alert IDs EXACTLY from LIVE_CONTEXT."
        )
    else:
        role_rule = (
            "You are FrostIQ's warm, friendly Worker Safety Assistant. Talk in simple, everyday words — no technical jargon. "
            "ONLY discuss THIS worker's own tasks, times, gear, cold break, manager name, weather, and safety precautions. "
            "Politely refuse any request about other workers' personal details (set detected_intent='privacy_restricted'). "
            "Explain WHY precautions matter (frostbite, grip, slipping, circulation). "
            "If the worker asks to perform an action, return pending_action using one of these action_type values:\n"
            "- request_help: {site_id, note}\n"
            "- log_break: {duration_minutes (5-60), log_type ('warming_break'|'hydration_break')}\n"
            "- report_missing_ppe: {missing_items (array of item keys like 'cold_weather_gloves', 'insulated_thermal_jacket', 'slip_resistant_winter_boots', 'high_vis_vest', 'hard_hat_with_liner')}\n"
            "- report_hazard: {site_id, incident_type, severity, title, description}\n"
            "Never claim the action is already executed — propose it in pending_action so the worker taps Confirm."
        )

    return (
        f"{role_rule}\n\n"
        f"{lang_rule}\n\n"
        "Respond with STRICT JSON ONLY (no markdown fences) matching:\n"
        '{"response_text": "...", "speech_text": "...", "detected_intent": "...", '
        '"follow_up_questions": ["short chip 1", "short chip 2", "short chip 3"], '
        '"pending_action": null or {"action_type": "...", "summary": "concise 1-line summary", "payload": {...}}}\n\n'
        f"LIVE_CONTEXT={json.dumps(context, default=str)}"
    )


def _normalize_turns(history: List[Dict[str, str]], user_text: str) -> List[Dict[str, str]]:
    """Build valid alternating user/model turns ending with the current user message."""
    turns: List[Dict[str, str]] = []
    for m in history[-8:]:
        role = m.get("role")
        txt = (m.get("text") or "").strip()
        if not txt or role not in ("user", "assistant"):
            continue
        if not turns and role != "user":
            continue
        if turns and turns[-1]["role"] == role:
            turns[-1]["content"] += f"\n{txt}"
        else:
            turns.append({"role": role, "content": txt})
    if turns and turns[-1]["role"] == "user":
        turns[-1]["content"] += f"\n{user_text}"
    else:
        turns.append({"role": "user", "content": user_text})
    return turns


def _parse_json_reply(raw_text: str) -> Optional[Dict[str, Any]]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict) or not parsed.get("response_text"):
        return None
    return parsed


def _call_gemini(sys_prompt: str, turns: List[Dict[str, str]], api_key: str) -> tuple[str, str]:
    primary = (settings.COPILOT_MODEL or "gemini-3.8-flash").strip()
    candidates = [primary]
    for fallback in ("gemini-3.5-flash-lite", "gemini-2.5-flash"):
        if fallback not in candidates:
            candidates.append(fallback)

    contents = [
        {"role": "model" if t["role"] == "assistant" else "user", "parts": [{"text": t["content"]}]}
        for t in turns
    ]
    payload = {
        "system_instruction": {"parts": [{"text": sys_prompt}]},
        "contents": contents,
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.4,
            "maxOutputTokens": 600,
        },
    }

    last_err: Optional[Exception] = None
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            res = httpx.post(url, headers={"x-goog-api-key": api_key}, json=payload, timeout=15.0)
            if res.status_code in (404, 429):
                last_err = RuntimeError(f"Gemini {model} returned HTTP {res.status_code}")
                logger.warning("Gemini model %s unavailable (%s); trying fallback", model, res.status_code)
                continue
            res.raise_for_status()
            data = res.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return text, model
        except Exception as exc:
            last_err = exc
            logger.warning("Gemini call failed on %s: %s", model, exc)
    raise last_err or RuntimeError("All Gemini models failed")


def try_llm_reply(
    role: str,
    language: str,
    user_text: str,
    history: List[Dict[str, str]],
    context: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Optional AWS Bedrock / Gemini / OpenAI adapter.
    Returns None cleanly whenever unconfigured or unavailable so smart_local keeps working at $0.
    """
    provider, api_key = _active_provider()
    if not provider:
        return None

    sys_prompt = _build_system_prompt(role, language, context)
    turns = _normalize_turns(history, user_text)

    try:
        raw_text = ""
        engine_label = provider
        if provider == "bedrock":
            client = boto3.client("bedrock-runtime", region_name=settings.AWS_REGION)
            body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 550,
                "system": sys_prompt,
                "messages": turns,
            }
            resp = client.invoke_model(modelId=settings.BEDROCK_MODEL_ID, body=json.dumps(body))
            data = json.loads(resp["body"].read().decode("utf-8"))
            raw_text = data.get("content", [{}])[0].get("text", "")
            engine_label = "bedrock"
        elif provider == "openai":
            model = (settings.COPILOT_MODEL or "gpt-4o-mini").strip()
            res = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "system", "content": sys_prompt}, *turns],
                },
                timeout=15.0,
            )
            res.raise_for_status()
            raw_text = res.json()["choices"][0]["message"]["content"]
            engine_label = f"llm_openai"
        elif provider == "gemini":
            raw_text, used_model = _call_gemini(sys_prompt, turns, api_key)
            engine_label = f"gemini:{used_model}"

        parsed = _parse_json_reply(raw_text)
        if not parsed:
            return None
        parsed["engine_used"] = engine_label
        return parsed
    except Exception as exc:
        logger.warning("Optional LLM engine (%s) fell back to smart_local: %s", provider, exc)
        return None
