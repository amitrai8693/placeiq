import asyncio
import hashlib
import json
import os
import re
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
import httpx
from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError

UNSAFE_TOPICS = [
    "hack", "exploit", "bypass", "cheat", "steal", "weapon", "bomb",
    "gambling", "write malware", "ddos",
]

SUPPORTED_LANGUAGES: List[Dict[str, str]] = [
    {"code": "auto", "label": "Auto Detect", "native_label": "Auto Detect"},
    {"code": "en", "label": "English", "native_label": "English"},
    {"code": "hi", "label": "Hindi", "native_label": "हिन्दी"},
    {"code": "mr", "label": "Marathi", "native_label": "मराठी"},
    {"code": "hinglish", "label": "Hinglish", "native_label": "Hinglish"},
    {"code": "ta", "label": "Tamil", "native_label": "தமிழ்"},
    {"code": "te", "label": "Telugu", "native_label": "తెలుగు"},
    {"code": "gu", "label": "Gujarati", "native_label": "ગુજરાતી"},
    {"code": "bn", "label": "Bengali", "native_label": "বাংলা"},
    {"code": "kn", "label": "Kannada", "native_label": "ಕನ್ನಡ"},
    {"code": "ml", "label": "Malayalam", "native_label": "മലയാളം"},
    {"code": "pa", "label": "Punjabi", "native_label": "ਪੰਜਾਬੀ"},
    {"code": "es", "label": "Spanish", "native_label": "Español"},
    {"code": "fr", "label": "French", "native_label": "Français"},
    {"code": "de", "label": "German", "native_label": "Deutsch"},
]

LANGUAGE_MAP: Dict[str, str] = {item["code"]: item["label"] for item in SUPPORTED_LANGUAGES}

TEXT_MODEL_CANDIDATES: List[str] = [
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-latest",
]
_PER_ATTEMPT_TIMEOUT_SEC = 12.0

LIVE_MODEL_CANDIDATES: List[str] = [
    "gemini-3.1-flash-live-preview",
    "gemini-3.8-live",
    "gemini-4-live",
    "gemini-2.5-flash-native-audio-latest",
    "gemini-2.5-flash-native-audio-preview-12-2025",
]

# Cache discovered models per API key hash for 15 minutes
_MODEL_DISCOVERY_CACHE: Dict[str, Dict[str, Any]] = {}
_DISCOVERY_TTL_SECONDS = 900

MOCK_QUESTIONS = {
    "Technical": {
        "Easy": [
            "Explain the difference between a list and a tuple in Python, or var/let/const in JavaScript.",
            "What is indexing in SQL databases and when can an index hurt write performance?",
            "Walk through how HTTP GET differs from POST and what status codes 200, 401, and 403 mean.",
        ],
        "Medium": [
            "Design a rate-limited REST API endpoint. How do you choose between token bucket and sliding window?",
            "Explain ACID properties in relational databases and give an example of a race condition prevented by transactions.",
            "How would you optimize a slow React dashboard rendering 5,000 rows from an API?",
        ],
        "Hard": [
            "Architect a scalable campus placement notification system handling 50,000 concurrent drive alerts.",
            "Compare tree-based ML models (XGBoost) vs Logistic Regression for tabular prediction when interpretability matters.",
            "Explain how you prevent SQL injection, XSS, and prompt injection in an AI-powered web application.",
        ],
    },
    "HR": {
        "Easy": ["Tell me about yourself and why you are interested in this role."],
        "Medium": ["What is one technical mistake you made in a project, and how did you resolve it?"],
        "Hard": ["If you receive two competing campus offers or tight deadlines, how do you handle ethical trade-offs?"],
    },
    "Behavioral": {
        "Easy": ["Describe a team project where you helped unblock a teammate."],
        "Medium": ["Tell me about a time you had to learn a completely new framework under a tight deadline (STAR format)."],
        "Hard": ["Describe a disagreement with a teammate on technical architecture and how you reached consensus."],
    },
}


def get_gemini_api_key() -> str:
    env_val = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_val:
        return env_val
    return (get_settings().GEMINI_API_KEY or "").strip()


def require_gemini_api_key() -> str:
    api_key = get_gemini_api_key()
    if not api_key:
        raise AppError(
            503,
            "GEMINI_NOT_CONFIGURED",
            "Google Gemini API key is not configured yet. Add GEMINI_API_KEY to backend/.env and restart the backend.",
        )
    return api_key


def sanitize_gemini_error(err: Exception, api_key: str = "") -> AppError:
    raw = str(err or "Unknown Gemini API error")
    if api_key:
        raw = raw.replace(api_key, "[REDACTED]")
    low = raw.lower()
    if "503" in raw or "unavailable" in low or "high demand" in low or "overloaded" in low:
        return AppError(
            503,
            "GEMINI_TEMPORARILY_UNAVAILABLE",
            "Google Gemini is experiencing a temporary traffic spike. Please wait a few seconds and try again.",
        )
    if "429" in raw or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return AppError(
            429,
            "GEMINI_QUOTA_EXCEEDED",
            "Gemini free-tier rate limit or quota reached. Please wait a moment and try again.",
        )
    if "401" in raw or "403" in raw or "api_key_invalid" in low or "permission_denied" in low or "api key not valid" in low:
        return AppError(
            502,
            "GEMINI_INVALID_KEY",
            "Google Gemini API key was rejected or lacks permission. Please verify GEMINI_API_KEY in backend/.env.",
        )
    if "timeout" in low or "timed out" in low:
        return AppError(
            504,
            "GEMINI_TIMEOUT",
            "Google Gemini API took too long to respond. Please try again.",
        )
    if "404" in raw or "not found" in low or "not supported" in low:
        return AppError(
            502,
            "GEMINI_MODEL_UNAVAILABLE",
            f"Configured Gemini model is unavailable on this API key: {raw[:220]}",
        )
    return AppError(
        502,
        "GEMINI_UPSTREAM_ERROR",
        f"Google Gemini API error: {raw[:220]}",
    )


def create_genai_client(api_key: Optional[str] = None, *, api_version: Optional[str] = "v1beta") -> genai.Client:
    key = api_key or require_gemini_api_key()
    if api_version:
        return genai.Client(api_key=key, http_options={"api_version": api_version})
    return genai.Client(api_key=key)


async def resolve_gemini_models(api_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Discover active text (generateContent) and Live Audio (bidiGenerateContent) models
    for the configured API key, prioritizing free-tier Flash models.
    """
    settings = get_settings()
    configured_text = (os.environ.get("GEMINI_MODEL") or settings.GEMINI_MODEL or "gemini-3.5-flash").strip()
    configured_live = (
        os.environ.get("GEMINI_LIVE_MODEL") or settings.GEMINI_LIVE_MODEL or "gemini-3.1-flash-live-preview"
    ).strip()

    key = (api_key if api_key is not None else get_gemini_api_key()).strip()
    if not key:
        return {
            "configured": False,
            "text_model": configured_text,
            "live_model": configured_live,
            "voice_supported": False,
            "discovered": False,
        }

    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    cached = _MODEL_DISCOVERY_CACHE.get(key_hash)
    if cached and (time.time() - cached["ts"]) < _DISCOVERY_TTL_SECONDS:
        return cached["data"]

    text_model = configured_text
    live_model = configured_live
    text_candidates: List[str] = [configured_text] + [m for m in TEXT_MODEL_CANDIDATES if m != configured_text]
    discovered = False
    voice_supported = True

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
                headers={"x-goog-api-key": key},
            )
        if resp.status_code == 200:
            models = resp.json().get("models", [])
            gen_models: List[str] = []
            bidi_models: List[str] = []
            for m in models:
                name = str(m.get("name", "")).removeprefix("models/")
                methods = m.get("supportedGenerationMethods", []) or []
                if "generateContent" in methods:
                    gen_models.append(name)
                if "bidiGenerateContent" in methods:
                    bidi_models.append(name)

            discovered = True
            if gen_models:
                ordered: List[str] = []
                stale_defaults = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.5-flash")
                if configured_text in gen_models and configured_text not in stale_defaults:
                    ordered.append(configured_text)
                for c in TEXT_MODEL_CANDIDATES:
                    if c in gen_models and c not in ordered:
                        ordered.append(c)
                for g in gen_models:
                    low_g = g.lower()
                    if "flash" in low_g and not any(x in low_g for x in ("tts", "image", "audio", "lite-preview")) and g not in ordered:
                        ordered.append(g)
                if not ordered:
                    ordered = [gen_models[0]]
                text_model = ordered[0]
                text_candidates = ordered

            if bidi_models:
                if configured_live in bidi_models:
                    live_model = configured_live
                else:
                    picked_live = next((c for c in LIVE_MODEL_CANDIDATES if c in bidi_models), None)
                    if not picked_live:
                        picked_live = next((b for b in bidi_models if "flash" in b.lower() or "live" in b.lower()), bidi_models[0])
                    live_model = picked_live
                voice_supported = True
            else:
                voice_supported = False
    except Exception:
        # Network discovery failure falls back cleanly to configured defaults
        discovered = False

    result = {
        "configured": True,
        "text_model": text_model,
        "text_candidates": text_candidates,
        "live_model": live_model,
        "voice_supported": voice_supported,
        "discovered": discovered,
    }
    _MODEL_DISCOVERY_CACHE[key_hash] = {"ts": time.time(), "data": result}
    return result


def _is_retryable_gemini_error(exc: Exception) -> bool:
    raw = str(exc or "")
    low = raw.lower()
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return True
    if any(tok in low for tok in ("401", "403", "api_key_invalid", "api key not valid", "permission_denied")):
        return False
    return any(
        tok in low
        for tok in (
            "503",
            "unavailable",
            "high demand",
            "overloaded",
            "429",
            "resource_exhausted",
            "quota",
            "rate limit",
            "500",
            "internal",
            "504",
            "timeout",
            "timed out",
            "404",
            "not found",
            "not supported",
            "400",
            "invalid_argument",
            "empty response",
        )
    )


def _config_for_model(config: types.GenerateContentConfig, model_name: str, *, allow_thinking_override: bool = True) -> types.GenerateContentConfig:
    if "lite" in model_name.lower() or not allow_thinking_override:
        if getattr(config, "thinking_config", None) is not None:
            return config.model_copy(update={"thinking_config": None})
    return config


async def _generate_with_fallback(
    api_key: str,
    models_info: Dict[str, Any],
    *,
    contents: Any,
    config: types.GenerateContentConfig,
) -> Tuple[Any, str]:
    raw_candidates = list(models_info.get("text_candidates") or [models_info.get("text_model", "gemini-3-flash-preview")])
    candidates: List[str] = []
    for c in raw_candidates:
        if c and c not in candidates:
            candidates.append(c)
    candidates = candidates[:4]

    client = create_genai_client(api_key)
    last_exc: Optional[Exception] = None
    for idx, model_name in enumerate(candidates):
        try:
            resp = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=_config_for_model(config, model_name),
                ),
                timeout=_PER_ATTEMPT_TIMEOUT_SEC,
            )
            if not (getattr(resp, "text", None) or "").strip():
                raise RuntimeError(f"Empty response from {model_name}")
            return resp, model_name
        except Exception as exc:
            last_exc = exc
            if not _is_retryable_gemini_error(exc):
                raise sanitize_gemini_error(exc, api_key)
            if idx < len(candidates) - 1:
                await asyncio.sleep(0.25)
                continue
    raise sanitize_gemini_error(last_exc or RuntimeError("Gemini request failed"), api_key)


async def _stream_with_fallback(
    api_key: str,
    models_info: Dict[str, Any],
    *,
    contents: Any,
    config: types.GenerateContentConfig,
) -> AsyncIterator[Tuple[str, str]]:
    raw_candidates = list(models_info.get("text_candidates") or [models_info.get("text_model", "gemini-3-flash-preview")])
    candidates: List[str] = []
    for c in raw_candidates:
        if c and c not in candidates:
            candidates.append(c)
    candidates = candidates[:4]

    client = create_genai_client(api_key)
    last_exc: Optional[Exception] = None
    for idx, model_name in enumerate(candidates):
        emitted = False
        try:
            stream = await asyncio.wait_for(
                client.aio.models.generate_content_stream(
                    model=model_name,
                    contents=contents,
                    config=_config_for_model(config, model_name),
                ),
                timeout=_PER_ATTEMPT_TIMEOUT_SEC,
            )
            stream_iter = stream.__aiter__()
            while True:
                try:
                    chunk = await asyncio.wait_for(stream_iter.__anext__(), timeout=_PER_ATTEMPT_TIMEOUT_SEC)
                except StopAsyncIteration:
                    break
                part_text = getattr(chunk, "text", None) or ""
                if part_text:
                    emitted = True
                    yield part_text, model_name
            if emitted:
                return
            last_exc = RuntimeError(f"Empty response stream from {model_name}")
        except Exception as exc:
            last_exc = exc
            if emitted or not _is_retryable_gemini_error(exc):
                raise sanitize_gemini_error(exc, api_key)
        if idx < len(candidates) - 1:
            await asyncio.sleep(0.25)
            continue
    if last_exc:
        raise sanitize_gemini_error(last_exc, api_key)
    raise AppError(502, "GEMINI_EMPTY_RESPONSE", "Gemini returned an empty stream. Please try again.")


def get_interview_questions(role: str, difficulty: str) -> List[Dict[str, str]]:
    diff = difficulty if difficulty in ("Easy", "Medium", "Hard") else "Medium"
    tech_pool = MOCK_QUESTIONS["Technical"][diff]
    hr_q = MOCK_QUESTIONS["HR"][diff][0]
    beh_q = MOCK_QUESTIONS["Behavioral"][diff][0]
    return [
        {"category": "Technical", "question": f"[{role}] {tech_pool[0]}"},
        {"category": "Technical", "question": f"[{role}] {tech_pool[1]}"},
        {"category": "Behavioral", "question": beh_q},
        {"category": "HR", "question": hr_q},
    ]


def _interview_language_note(language: str) -> str:
    code = (language or "auto").strip().lower()
    if code == "auto":
        return "Detect whether the candidate answered in English, Hindi, Marathi, or Hinglish, preserve the original meaning, and write strengths, improvements, sample_answer, and follow_up_question in that same language."
    if code == "hinglish":
        return "Evaluate fairly preserving the original Hinglish meaning, and write strengths, improvements, sample_answer, and follow_up_question in natural Hinglish (Roman script)."
    label = LANGUAGE_MAP.get(code, "English")
    return f"Evaluate fairly preserving the candidate's original meaning, and write strengths, improvements, sample_answer, and follow_up_question in {label}."


async def generate_interview_questions_with_gemini(
    role: str,
    difficulty: str,
    *,
    language: str = "auto",
) -> List[Dict[str, str]]:
    api_key = get_gemini_api_key()
    if not api_key:
        return get_interview_questions(role, difficulty)
    try:
        models_info = await resolve_gemini_models(api_key)
        lang_code = (language or "auto").strip().lower()
        lang_hint = (
            "English"
            if lang_code in ("auto", "en")
            else "natural Hinglish (Roman script)"
            if lang_code == "hinglish"
            else LANGUAGE_MAP.get(lang_code, "English")
        )
        prompt = (
            f"Create 4 realistic campus placement mock interview questions for role '{role}' at '{difficulty}' difficulty, "
            f"written clearly in {lang_hint}. Return ONLY a JSON array of 4 objects in order: "
            "2 with category 'Technical', 1 with category 'Behavioral', 1 with category 'HR'. "
            "Each object must have keys: category, question."
        )
        resp, _used_model = await _generate_with_fallback(
            api_key,
            models_info,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.5,
                max_output_tokens=2048,
                response_mime_type="application/json",
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        txt = resp.text or ""
        match = re.search(r"\[.*\]", txt, re.S)
        if match:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, list) and len(parsed) == 4 and all(
                isinstance(x, dict) and x.get("category") and x.get("question") for x in parsed
            ):
                return [{"category": str(x["category"]), "question": str(x["question"]).strip()} for x in parsed]
    except Exception:
        pass
    return get_interview_questions(role, difficulty)


async def transcribe_interview_audio(
    audio_bytes: bytes,
    mime_type: str,
    *,
    language: str = "auto",
    question: str = "",
) -> Dict[str, Any]:
    if not audio_bytes:
        raise AppError(400, "EMPTY_AUDIO", "Recorded audio is empty. Please speak clearly and try again.")
    api_key = require_gemini_api_key()
    models_info = await resolve_gemini_models(api_key)
    clean_mime = (mime_type or "audio/webm").split(";", 1)[0].strip().lower()
    if not clean_mime.startswith("audio/"):
        clean_mime = "audio/webm"

    # Short-circuit completely silent PCM WAV clips without calling Gemini
    if clean_mime == "audio/wav" and len(audio_bytes) > 44:
        try:
            import io
            import struct
            import wave

            with wave.open(io.BytesIO(audio_bytes), "rb") as w:
                if w.getsampwidth() == 2:
                    frames = w.readframes(w.getnframes())
                    if frames:
                        samples = struct.unpack(f"<{len(frames) // 2}h", frames)
                        if max(abs(s) for s in samples) < 120:
                            return {
                                "transcript": "",
                                "detected_language": "none",
                                "engine": f"gemini:{models_info['text_model']}",
                            }
        except Exception:
            pass

    lang_code = (language or "auto").strip().lower()
    if lang_code == "auto":
        lang_instruction = (
            "Automatically detect whether the candidate is speaking English, Hindi (Devanagari), "
            "Marathi (Devanagari), or Hinglish (Roman-script Hindi + English technical terms) and transcribe in that matching script."
        )
    elif lang_code == "hinglish":
        lang_instruction = "Transcribe Hinglish accurately in Roman script, preserving Hindi phrases and English technical terms."
    else:
        lang_label = LANGUAGE_MAP.get(lang_code, "English")
        lang_instruction = f"The candidate selected {lang_label}. Transcribe accurately in {lang_label} script/spelling while keeping technical terms accurate."

    prompt = (
        "You are a strict verbatim speech-to-text transcriber. Listen ONLY to the attached audio file. "
        f"{lang_instruction}\n"
        "CRITICAL RULES:\n"
        "- Transcribe ONLY words actually spoken in the audio with accurate punctuation.\n"
        "- If the audio is silent, contains only background noise/clicks/breathing, or has no intelligible spoken words, you MUST return {\"transcript\": \"\", \"detected_language\": \"none\"}.\n"
        "- NEVER invent, fabricate, guess, or generate synthetic interview sentences.\n"
        'Return ONLY valid JSON: {"transcript": "...", "detected_language": "en|hi|mr|hinglish|none"}'
    )
    _ = question  # Do not bias silent-audio transcription with question text
    try:
        resp, used_model = await _generate_with_fallback(
            api_key,
            models_info,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
                prompt,
            ],
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=2048,
                response_mime_type="application/json",
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        raw = (resp.text or "").strip()
        transcript = ""
        detected = lang_code
        match = re.search(r"\{.*\}", raw, re.S)
        if match:
            try:
                parsed = json.loads(match.group(0))
                transcript = str(parsed.get("transcript") or "").strip()
                detected = str(parsed.get("detected_language") or lang_code).strip()
            except Exception:
                transcript = raw
        elif raw and not raw.startswith("{"):
            transcript = raw
        return {
            "transcript": transcript,
            "detected_language": detected,
            "engine": f"gemini:{used_model}",
        }
    except AppError:
        raise
    except Exception as exc:
        raise sanitize_gemini_error(exc, api_key)


async def evaluate_interview_answer(
    role: str,
    difficulty: str,
    category: str,
    question: str,
    answer: str,
    *,
    language: str = "auto",
    prior_turns: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    api_key = get_gemini_api_key()
    if api_key:
        models_info = await resolve_gemini_models(api_key)
        prior_summary = ""
        if prior_turns:
            answered_prior = [t for t in prior_turns if t.get("answer")]
            if answered_prior:
                lines = [
                    f"- Q{t.get('index', 0) + 1} ({t.get('category', '')}): {t.get('question', '')} -> Candidate said: {str(t.get('answer', ''))[:180]}"
                    for t in answered_prior[-3:]
                ]
                prior_summary = "\nPrevious Interview Context:\n" + "\n".join(lines)

        lang_note = _interview_language_note(language)
        prompt = (
            f"You are a senior technical & HR interviewer evaluating a candidate for {role} ({difficulty} level). "
            f"Round Category: {category}.\n"
            f"Question: {question}\n"
            f"Candidate Spoken/Submitted Answer: {answer}\n"
            f"{prior_summary}\n\n"
            f"Evaluation Instructions:\n- {lang_note}\n"
            "- Evaluate the actual substance of the answer fairly.\n"
            "- Generate one sharp, relevant follow-up question tailored directly to what the candidate said.\n"
            "Return ONLY valid JSON with keys: "
            "score (number 1 to 10), "
            "strengths (array of 2 concise strings), "
            "improvements (array of 2 concise strings), "
            "sample_answer (concise ideal answer string), "
            "follow_up_question (single relevant follow-up question string)."
        )
        try:
            resp, used_model = await _generate_with_fallback(
                api_key,
                models_info,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    max_output_tokens=2048,
                    response_mime_type="application/json",
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
            txt = resp.text or ""
            match = re.search(r"\{.*\}", txt, re.S)
            if match:
                parsed = json.loads(match.group(0))
                score_val = round(min(10.0, max(1.0, float(parsed.get("score", 6.0)))), 1)
                return {
                    "score": score_val,
                    "strengths": [str(s) for s in (parsed.get("strengths") or [])[:3]] or ["Clear attempt at answering the question."],
                    "improvements": [str(s) for s in (parsed.get("improvements") or [])[:3]] or ["Add concrete trade-offs and measurable outcomes."],
                    "sample_answer": str(parsed.get("sample_answer") or "").strip(),
                    "follow_up_question": str(parsed.get("follow_up_question") or "").strip(),
                    "engine": f"gemini:{used_model}",
                }
        except AppError:
            raise
        except Exception as exc:
            raise sanitize_gemini_error(exc, api_key)

    # Deterministic Mock AI Evaluation Engine (when Gemini is not configured for Mock Interview page)
    words = re.findall(r"\b\w+\b", answer or "")
    wc = len(words)
    has_tech_terms = any(
        k in (answer or "").lower()
        for k in ("complexity", "index", "cache", "api", "async", "database", "react", "model", "metric", "star", "team", "test", "scale", "o(")
    )
    has_numbers = bool(re.search(r"\d+", answer or ""))

    base = 4.5
    if wc >= 25:
        base += 1.8
    elif wc >= 12:
        base += 1.0
    if has_tech_terms:
        base += 1.7
    if has_numbers:
        base += 1.0
    score = round(min(9.5, max(2.0, base)), 1)

    strengths = []
    if wc >= 18:
        strengths.append("Provided a structured, detailed explanation rather than a one-line reply.")
    if has_tech_terms:
        strengths.append("Used concrete engineering/domain terminology relevant to the role.")
    if not strengths:
        strengths.append("Clear, direct communication style.")

    improvements = []
    if wc < 25:
        improvements.append("Elaborate with a concrete example, edge case, or trade-off analysis.")
    if not has_numbers:
        improvements.append("Quantify impact or complexity (e.g., Big-O time/space, latency %, or team size).")
    if category == "Behavioral" and "result" not in (answer or "").lower():
        improvements.append("Frame behavioral stories using Situation -> Task -> Action -> Result (STAR).")

    sample = (
        f"For a {role} role, a strong answer defines the core concept first, compares trade-offs (e.g., latency vs consistency or O(log n) vs O(n)), "
        "and closes with a real project example showing measurable impact."
    )

    return {
        "score": score,
        "strengths": strengths,
        "improvements": improvements,
        "sample_answer": sample,
        "follow_up_question": f"Can you share a real example or edge case from your {role} work related to this answer?",
        "engine": "mock-ai-engine (set GEMINI_API_KEY for live LLM)",
    }


def build_student_coach_context(db: Session, current_user: Any) -> Dict[str, Any]:
    """Build grounded student personalization context strictly from existing DB records."""
    from app.models.platform import MockInterview, Prediction, Roadmap, RoleCatalog
    from app.models.recruitment import Application, Company, Drive, Job
    from app.models.student import Certification, Internship, Project, Resume, Skill, Student, StudentSkill
    from app.models.timscdr import PlacementStatistic
    from app.routers.jobs import evaluate_eligibility

    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        return {
            "name": current_user.name,
            "program": "MCA",
            "branch": "MCA",
            "cgpa": 0.0,
            "target_role": "Software Development Engineer",
            "skills": [],
            "projects": [],
            "internships": [],
            "certifications": [],
            "applications": [],
            "open_jobs": [],
        }

    skill_rows = (
        db.query(Skill.name, StudentSkill.level)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == current_user.id)
        .all()
    )
    projects = db.query(Project).filter(Project.student_id == current_user.id).limit(6).all()
    internships = db.query(Internship).filter(Internship.student_id == current_user.id).limit(5).all()
    certs = db.query(Certification).filter(Certification.student_id == current_user.id).limit(6).all()
    latest_resume = (
        db.query(Resume)
        .filter(Resume.student_id == current_user.id)
        .order_by(Resume.id.desc())
        .first()
    )
    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.student_id == current_user.id)
        .order_by(Prediction.id.desc())
        .first()
    )
    roadmap = (
        db.query(Roadmap)
        .filter(Roadmap.student_id == current_user.id)
        .order_by(Roadmap.id.desc())
        .first()
    )
    interviews = (
        db.query(MockInterview)
        .filter(MockInterview.student_id == current_user.id)
        .order_by(MockInterview.id.desc())
        .limit(3)
        .all()
    )
    app_rows = (
        db.query(Application, Job, Company)
        .join(Job, Application.job_id == Job.id)
        .join(Company, Job.company_id == Company.id)
        .filter(Application.student_id == current_user.id)
        .order_by(Application.applied_at.desc())
        .limit(8)
        .all()
    )
    open_rows = (
        db.query(Job, Company)
        .join(Company, Job.company_id == Company.id)
        .filter(Job.status == "open")
        .limit(12)
        .all()
    )
    drive_map = {d.job_id: d for d in db.query(Drive).all()}
    target_role_row = db.query(RoleCatalog).filter(RoleCatalog.name == student.target_role).first()

    st_skill_names = [r[0] for r in skill_rows]
    st_skill_set = {s.lower() for s in st_skill_names}
    missing_role_skills = (
        [sk for sk in (target_role_row.required_skills or []) if sk.lower() not in st_skill_set]
        if target_role_row
        else []
    )

    open_jobs = []
    for job, comp in open_rows:
        elig = evaluate_eligibility(student, job)
        drv = drive_map.get(job.id)
        open_jobs.append(
            {
                "title": job.title,
                "company": comp.name,
                "package_lpa": job.package_lpa,
                "location": job.location,
                "eligible": elig["eligible"],
                "min_cgpa": job.min_cgpa,
                "is_drive": bool(drv),
                "drive_mode": drv.mode if drv else None,
            }
        )
    # Prioritize eligible jobs first in prompt context
    open_jobs.sort(key=lambda j: (j["eligible"], j["package_lpa"]), reverse=True)

    cohorts = (
        db.query(PlacementStatistic)
        .filter(PlacementStatistic.verification_status == "verified")
        .order_by(PlacementStatistic.passing_year.desc())
        .limit(3)
        .all()
    )

    return {
        "name": student.display_name or current_user.name,
        "roll_no": student.roll_no,
        "program": student.program,
        "year": student.year,
        "batch_division": student.batch_division,
        "academic_year": student.academic_year,
        "semester": student.semester,
        "branch": student.branch,
        "passout_year": student.passout_year,
        "cgpa": student.cgpa,
        "backlogs": student.backlogs,
        "tenth_pct": student.tenth_pct,
        "twelfth_pct": student.twelfth_pct,
        "target_role": student.target_role,
        "about": (student.about or "")[:300],
        "has_github": bool((student.github_url or "").strip()),
        "has_linkedin": bool((student.linkedin_url or "").strip()),
        "skills": [{"name": name, "level": lvl} for name, lvl in skill_rows],
        "missing_target_role_skills": missing_role_skills[:8],
        "projects": [
            {"title": p.title, "tech_stack": p.tech_stack, "description": (p.description or "")[:140]}
            for p in projects
        ],
        "internships": [
            {"company": i.company, "role": i.role, "duration_months": i.duration_months}
            for i in internships
        ],
        "certifications": [{"name": c.title, "issuer": c.issuer} for c in certs],
        "latest_resume": {
            "ats_score": latest_resume.ats_score,
            "parsed_skills": list((latest_resume.parsed_json or {}).get("extracted_skills") or [])[:12],
        }
        if latest_resume
        else None,
        "prediction": {
            "probability": latest_pred.probability,
            "risk_level": latest_pred.risk_level,
            "predicted_package_band": latest_pred.predicted_package_band,
            "factors": (latest_pred.factors or [])[:5],
        }
        if latest_pred
        else None,
        "roadmap": {
            "target_role": roadmap.target_role,
            "total_weeks": len(roadmap.plan or []),
            "completed_weeks": sum(1 for v in (roadmap.progress or {}).values() if v),
        }
        if roadmap
        else None,
        "recent_mock_interviews": [
            {"role": m.role, "difficulty": m.difficulty, "score": m.score} for m in interviews
        ],
        "applications": [
            {
                "job_title": j.title,
                "company": c.name,
                "status": a.status,
                "package_lpa": j.package_lpa,
                "match_score": a.match_score,
            }
            for a, j, c in app_rows
        ],
        "open_jobs": open_jobs[:8],
        "timscdr_recent_cohorts": [
            {
                "batch": c.batch_label,
                "confirmed_placements": c.confirmed_total_count,
                "final_placements": c.placed_count,
                "unique_recruiters": c.unique_recruiters_count,
            }
            for c in cohorts
        ],
    }


def _language_directive(language: str) -> str:
    code = (language or "auto").strip().lower()
    if code == "auto":
        return (
            "LANGUAGE POLICY (AUTO DETECT): Automatically detect the language, script, and code-switching style "
            "of the student's LATEST message (English, Hindi in Devanagari, Marathi in Devanagari, Hinglish in Roman script, "
            "or any other major language) and respond naturally in that SAME language and style. "
            "Even if earlier conversation turns were in a different language, seamlessly keep all prior context while responding in the latest message's language."
        )
    if code == "hinglish":
        return (
            "LANGUAGE POLICY (HINGLISH): Respond naturally in conversational Hinglish (Roman-script Hindi mixed with clear English career/technical terms, "
            "as spoken by Indian college students). Maintain full context from previous turns even if earlier messages were in another language."
        )
    label = LANGUAGE_MAP.get(code, code.upper())
    return (
        f"LANGUAGE POLICY ({label}): Always respond clearly, naturally, and respectfully in {label}. "
        "Maintain full memory and context from previous conversation turns even if earlier messages were in a different language."
    )


def build_career_coach_system_instruction(
    student_context: Dict[str, Any],
    language: str = "auto",
    *,
    voice_mode: bool = False,
) -> str:
    lang_rule = _language_directive(language)
    voice_rule = (
        "\nVOICE CONVERSATION STYLE:\n"
        "- Speak naturally like an encouraging, sharp human career mentor.\n"
        "- Keep spoken responses concise (typically 2-4 clear sentences unless asked for a detailed walkthrough).\n"
        "- Avoid markdown syntax like **, bullet lists, or raw URLs when speaking aloud; explain smoothly in natural speech.\n"
        "- Be ready for interruptions and natural back-and-forth mock interview or Q&A flow.\n"
        if voice_mode
        else "\nTEXT CHAT STYLE:\n"
        "- Be structured, actionable, warm, and human-like.\n"
        "- Use concise formatting where helpful, tailored directly to the student's real data.\n"
    )
    compact_profile = json.dumps(student_context, ensure_ascii=False)
    return (
        "You are PlaceIQ Career Coach, an expert AI Career & Placement Mentor for TIMSCDR students.\n\n"
        "CORE SPECIALTIES:\n"
        "1. Career planning and personalized role recommendations\n"
        "2. Resume building, bullet quantification, and ATS optimization\n"
        "3. Technical, DSA, system design, HR, and behavioral interview preparation\n"
        "4. Interactive mock interview practice and actionable feedback\n"
        "5. Campus job, placement drive, and internship guidance\n"
        "6. Skill-gap analysis and practical upskilling priorities\n"
        "7. Learning roadmap guidance\n"
        "8. Campus placement preparation strategy\n"
        "9. Explaining the student's PlaceIQ Placement Prediction probability, risk level, and contributing factors\n\n"
        f"{lang_rule}\n"
        f"{voice_rule}\n"
        "STRICT FACTUAL GROUNDING & HONESTY RULES:\n"
        "- Base all personalization STRICTLY on the Verified Student & Campus Context JSON below.\n"
        "- NEVER invent, fabricate, or guess job openings, company visits, salary packages, placement statistics, or student projects/internships/certifications.\n"
        "- If a student has 0 projects, missing CGPA/marks, or no resume uploaded, say so constructively and guide them to update that exact section in PlaceIQ.\n"
        "- If asked an unrelated non-career/non-study question (e.g., cooking recipes, movie gossip, politics), politely steer back to career, skills, interviews, or campus placements in the user's language.\n\n"
        f"VERIFIED STUDENT & CAMPUS CONTEXT JSON:\n{compact_profile}"
    )


def _history_to_genai_contents(history: List[Dict[str, str]], latest_message: str) -> List[types.Content]:
    contents: List[types.Content] = []
    for item in history[-16:]:
        text = (item.get("content") or "").strip()
        if not text:
            continue
        role = "model" if item.get("role") == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=latest_message)]))
    return contents


def _check_safety_guardrail(message: str) -> Optional[str]:
    low = (message or "").lower()
    if any(bad in low for bad in UNSAFE_TOPICS):
        return (
            "I can only assist with campus placements, career planning, resume optimization, "
            "interview prep, and technical skills. Please ask a career-related question!"
        )
    return None


async def generate_career_chat_reply(
    message: str,
    student_context: Dict[str, Any],
    history: Optional[List[Dict[str, str]]] = None,
    language: str = "auto",
) -> Dict[str, Any]:
    refusal = _check_safety_guardrail(message)
    if refusal:
        return {
            "reply": refusal,
            "engine": "safety-guardrail",
            "refused": True,
            "language": language,
        }

    api_key = require_gemini_api_key()
    models_info = await resolve_gemini_models(api_key)
    sys_instruction = build_career_coach_system_instruction(student_context, language=language, voice_mode=False)
    contents = _history_to_genai_contents(history or [], message)

    settings = get_settings()
    try:
        resp, used_model = await _generate_with_fallback(
            api_key,
            models_info,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=sys_instruction,
                temperature=0.6,
                max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        reply_text = (resp.text or "").strip()
        if not reply_text:
            raise AppError(502, "GEMINI_EMPTY_RESPONSE", "Gemini returned an empty response. Please try rephrasing.")
        return {
            "reply": reply_text,
            "engine": f"gemini:{used_model}",
            "refused": False,
            "language": language,
        }
    except AppError:
        raise
    except Exception as exc:
        raise sanitize_gemini_error(exc, api_key)


async def stream_career_chat_reply(
    message: str,
    student_context: Dict[str, Any],
    history: Optional[List[Dict[str, str]]] = None,
    language: str = "auto",
) -> AsyncIterator[Tuple[str, bool, str]]:
    """
    Yields tuples of `(chunk_text, refused, engine)`.
    Uses real Google Gemini Flash async streaming (`generate_content_stream`).
    """
    refusal = _check_safety_guardrail(message)
    if refusal:
        yield (refusal, True, "safety-guardrail")
        return

    api_key = require_gemini_api_key()
    models_info = await resolve_gemini_models(api_key)
    sys_instruction = build_career_coach_system_instruction(student_context, language=language, voice_mode=False)
    contents = _history_to_genai_contents(history or [], message)
    settings = get_settings()

    try:
        config = types.GenerateContentConfig(
            system_instruction=sys_instruction,
            temperature=0.6,
            max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
        async for part_text, used_model in _stream_with_fallback(
            api_key,
            models_info,
            contents=contents,
            config=config,
        ):
            yield (part_text, False, f"gemini:{used_model}")
    except AppError:
        raise
    except Exception as exc:
        raise sanitize_gemini_error(exc, api_key)
