import asyncio
import json
import secrets
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import jwt
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.core.security import create_voice_session_token, decode_token
from app.models.platform import ChatMessage
from app.models.user import User
from app.services.ai_service import (
    LANGUAGE_MAP,
    SUPPORTED_LANGUAGES,
    build_career_coach_system_instruction,
    build_student_coach_context,
    create_genai_client,
    generate_career_chat_reply,
    require_gemini_api_key,
    resolve_gemini_models,
    sanitize_gemini_error,
    stream_career_chat_reply,
)

router = APIRouter(prefix="/chat", tags=["career-chat"])

# In-memory sliding-window rate limiters per student
_RATE_BUCKETS: Dict[int, List[float]] = defaultdict(list)
_VOICE_SESSION_BUCKETS: Dict[int, List[float]] = defaultdict(list)

# Single-use voice session nonces: jti -> (user_id, expires_epoch)
_VOICE_NONCES: Dict[str, tuple[int, float]] = {}

FREE_TIER_NOTES: List[str] = [
    "Text Career Coach uses Google Gemini Flash free-tier availability (subject to Google AI Studio RPM/TPM caps).",
    "Real-Time Voice Conversation uses Google Gemini Live API native audio (subject to AI Studio free-tier concurrent session and TPM caps).",
    "Higher traffic, higher concurrency, or zero-data-retention guarantees require upgrading your Google AI Studio / Vertex AI project to a paid billing tier.",
]


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="auto", max_length=32)


class LiveSessionRequest(BaseModel):
    language: str = Field(default="auto", max_length=32)
    voice_name: str = Field(default="Aoede", max_length=32)


def _normalize_language(raw: str) -> str:
    code = (raw or "auto").strip().lower()
    if code in LANGUAGE_MAP:
        return code
    return "auto"


def _enforce_text_rate_limit(user_id: int) -> None:
    now = time.time()
    recent = [t for t in _RATE_BUCKETS[user_id] if now - t < 60]
    if len(recent) >= 20:
        raise AppError(429, "RATE_LIMITED", "Rate limit exceeded (20 messages/minute). Please wait briefly.")
    recent.append(now)
    _RATE_BUCKETS[user_id] = recent


def _enforce_voice_rate_limit(user_id: int) -> None:
    now = time.time()
    recent = [t for t in _VOICE_SESSION_BUCKETS[user_id] if now - t < 3600]
    if len(recent) >= 10:
        raise AppError(429, "VOICE_RATE_LIMITED", "Voice session limit reached (10 sessions/hour). Please continue in Text Chat or try later.")
    recent.append(now)
    _VOICE_SESSION_BUCKETS[user_id] = recent


def _load_recent_history(db: Session, student_id: int, limit: int = 20) -> List[Dict[str, str]]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.student_id == student_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [{"role": r.role, "content": r.content} for r in rows]


@router.get("/status")
async def get_chat_status(
    _current_user: User = Depends(require_roles("STUDENT")),
):
    settings = get_settings()
    info = await resolve_gemini_models()
    return {
        "configured": info["configured"],
        "text_model": info["text_model"],
        "live_model": info["live_model"],
        "voice_supported": info["voice_supported"],
        "discovered": info["discovered"],
        "supported_languages": SUPPORTED_LANGUAGES,
        "free_tier_notes": FREE_TIER_NOTES,
        "limits": {
            "text_rpm": 20,
            "voice_sessions_per_hour": 10,
            "max_voice_session_seconds": settings.GEMINI_VOICE_MAX_SESSION_SECONDS,
        },
    }


@router.get("/history")
def get_chat_history(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.student_id == current_user.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(60)
        .all()
    )
    rows.reverse()
    return [
        {
            "id": r.id,
            "role": r.role,
            "content": r.content,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.delete("/history", status_code=204)
def clear_chat_history(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    db.query(ChatMessage).filter(ChatMessage.student_id == current_user.id).delete()
    db.commit()


@router.post("/message")
async def send_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    _enforce_text_rate_limit(current_user.id)
    clean_message = payload.message.strip()
    if not clean_message:
        raise AppError(400, "EMPTY_MESSAGE", "Message cannot be empty.")
    lang = _normalize_language(payload.language)

    ctx = build_student_coach_context(db, current_user)
    history = _load_recent_history(db, current_user.id, limit=16)

    ai_res = await generate_career_chat_reply(
        clean_message,
        ctx,
        history=history,
        language=lang,
    )

    db.add(ChatMessage(student_id=current_user.id, role="user", content=clean_message))
    db.add(ChatMessage(student_id=current_user.id, role="assistant", content=ai_res["reply"]))
    db.commit()

    return {
        "reply": ai_res["reply"],
        "engine": ai_res["engine"],
        "refused": ai_res["refused"],
        "language": lang,
    }


@router.post("/stream")
async def stream_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    _enforce_text_rate_limit(current_user.id)
    clean_message = payload.message.strip()
    if not clean_message:
        raise AppError(400, "EMPTY_MESSAGE", "Message cannot be empty.")
    lang = _normalize_language(payload.language)

    # Validate API key upfront (raises clean 503 JSON if GEMINI_API_KEY is missing)
    require_gemini_api_key()

    ctx = build_student_coach_context(db, current_user)
    history = _load_recent_history(db, current_user.id, limit=16)
    student_id = current_user.id

    async def event_stream():
        chunks: List[str] = []
        async for chunk_text, _refused, _engine in stream_career_chat_reply(
            clean_message,
            ctx,
            history=history,
            language=lang,
        ):
            chunks.append(chunk_text)
            yield chunk_text

        full_reply = "".join(chunks).strip()
        if full_reply:
            persist_db = SessionLocal()
            try:
                persist_db.add(ChatMessage(student_id=student_id, role="user", content=clean_message))
                persist_db.add(ChatMessage(student_id=student_id, role="assistant", content=full_reply))
                persist_db.commit()
            finally:
                persist_db.close()

    # Prefetch first chunk so upstream Gemini errors (429/401/502) return proper HTTP status codes
    gen = event_stream()
    try:
        first_chunk = await gen.__anext__()
    except StopAsyncIteration:
        raise AppError(502, "GEMINI_EMPTY_RESPONSE", "Gemini returned an empty response.")
    except AppError:
        raise
    except Exception as exc:
        raise sanitize_gemini_error(exc)

    async def combined_stream():
        yield first_chunk
        async for rest_chunk in gen:
            yield rest_chunk

    return StreamingResponse(combined_stream(), media_type="text/plain; charset=utf-8")


@router.post("/live/session")
async def create_live_voice_session(
    payload: LiveSessionRequest,
    current_user: User = Depends(require_roles("STUDENT")),
):
    _enforce_text_rate_limit(current_user.id)
    _enforce_voice_rate_limit(current_user.id)
    require_gemini_api_key()
    models_info = await resolve_gemini_models()
    if not models_info["voice_supported"]:
        raise AppError(
            502,
            "GEMINI_LIVE_UNAVAILABLE",
            f"No Gemini Live bidirectional audio model is currently enabled for this API key (checked {models_info['live_model']}).",
        )

    settings = get_settings()
    lang = _normalize_language(payload.language)
    voice_name = (payload.voice_name or "Aoede").strip() or "Aoede"

    # Prune expired nonces and issue single-use 5-minute WebSocket credential
    now_ts = time.time()
    for stale_jti in [k for k, (_, exp_ts) in _VOICE_NONCES.items() if exp_ts <= now_ts]:
        _VOICE_NONCES.pop(stale_jti, None)

    jti = secrets.token_urlsafe(18)
    ttl_seconds = 300
    _VOICE_NONCES[jti] = (current_user.id, now_ts + ttl_seconds)

    token = create_voice_session_token(
        subject=str(current_user.id),
        role=current_user.role,
        jti=jti,
        language=lang,
        token_version=int(current_user.token_version),
        ttl_seconds=ttl_seconds,
    )

    return {
        "ws_path": "/api/v1/chat/live/ws",
        "session_token": token,
        "expires_in_seconds": ttl_seconds,
        "max_session_seconds": settings.GEMINI_VOICE_MAX_SESSION_SECONDS,
        "model": models_info["live_model"],
        "language": lang,
        "voice_name": voice_name,
        "sample_rate_in": 16000,
        "sample_rate_out": 24000,
    }


def _authenticate_voice_ws(token: str, db: Session) -> tuple[User, str]:
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise ValueError("Voice session token expired")
    except Exception:
        raise ValueError("Invalid voice session token")

    if payload.get("type") != "voice_live":
        raise ValueError("Invalid token scope")

    jti = str(payload.get("jti") or "")
    nonce_entry = _VOICE_NONCES.pop(jti, None)
    if not nonce_entry:
        raise ValueError("Voice session token already used or invalid")
    nonce_uid, exp_ts = nonce_entry
    if time.time() > exp_ts:
        raise ValueError("Voice session token expired")

    uid = int(payload["sub"])
    if uid != nonce_uid:
        raise ValueError("Voice token subject mismatch")

    user = db.query(User).filter(User.id == uid).first()
    if not user or not user.is_active or user.status != "ACTIVE" or user.role.upper() != "STUDENT":
        raise ValueError("Student account inactive")
    if int(payload.get("tv", -1)) != int(user.token_version):
        raise ValueError("Session invalidated")

    now = datetime.now(timezone.utc)
    if user.locked_until and (user.locked_until.replace(tzinfo=timezone.utc) if user.locked_until.tzinfo is None else user.locked_until) > now:
        raise ValueError("Account temporarily locked")

    return user, _normalize_language(str(payload.get("lang") or "auto"))


@router.websocket("/live/ws")
async def voice_live_websocket(
    websocket: WebSocket,
    token: str = "",
    voice_name: str = "Aoede",
):
    await websocket.accept()
    db = SessionLocal()
    try:
        user, initial_lang = _authenticate_voice_ws(token, db)
        api_key = require_gemini_api_key()
        models_info = await resolve_gemini_models(api_key)
        ctx = build_student_coach_context(db, user)
        recent_history = _load_recent_history(db, user.id, limit=10)
    except Exception as exc:
        msg = exc.message if isinstance(exc, AppError) else str(exc)
        await websocket.send_json({"type": "error", "code": "VOICE_AUTH_ERROR", "message": msg})
        await websocket.close(code=4401)
        db.close()
        return

    history_summary = "\n".join(
        f"{'Student' if h['role'] == 'user' else 'Coach'}: {h['content'][:240]}"
        for h in recent_history[-6:]
    )
    sys_instruction = build_career_coach_system_instruction(ctx, language=initial_lang, voice_mode=True)
    if history_summary:
        sys_instruction += f"\n\nRECENT CONVERSATION MEMORY:\n{history_summary}"

    settings = get_settings()
    live_model = models_info["live_model"]
    live_config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name or "Aoede")
            )
        ),
        system_instruction=sys_instruction,
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS,
        ),
    )

    user_transcript_buf: List[str] = []
    model_transcript_buf: List[str] = []

    def _flush_voice_turn() -> None:
        u_txt = "".join(user_transcript_buf).strip()
        m_txt = "".join(model_transcript_buf).strip()
        user_transcript_buf.clear()
        model_transcript_buf.clear()
        if not u_txt and not m_txt:
            return
        persist_db = SessionLocal()
        try:
            if u_txt:
                persist_db.add(ChatMessage(student_id=user.id, role="user", content=u_txt))
            if m_txt:
                persist_db.add(ChatMessage(student_id=user.id, role="assistant", content=m_txt))
            persist_db.commit()
        finally:
            persist_db.close()

    try:
        client = create_genai_client(api_key, api_version="v1beta")
        async with client.aio.live.connect(model=live_model, config=live_config) as session:
            await websocket.send_json(
                {
                    "type": "ready",
                    "model": live_model,
                    "language": initial_lang,
                    "sample_rate_in": 16000,
                    "sample_rate_out": 24000,
                }
            )

            stop_event = asyncio.Event()

            async def client_to_gemini() -> None:
                try:
                    while not stop_event.is_set():
                        msg = await websocket.receive()
                        if msg.get("type") == "websocket.disconnect":
                            stop_event.set()
                            break
                        raw_bytes = msg.get("bytes")
                        if raw_bytes:
                            await session.send_realtime_input(
                                audio=types.Blob(data=raw_bytes, mime_type="audio/pcm;rate=16000")
                            )
                            continue
                        raw_text = msg.get("text")
                        if raw_text:
                            try:
                                ctrl = json.loads(raw_text)
                            except Exception:
                                continue
                            ctype = ctrl.get("type")
                            if ctype == "audio_end":
                                await session.send_realtime_input(audio_stream_end=True)
                            elif ctype == "language":
                                next_lang = _normalize_language(str(ctrl.get("language") or "auto"))
                                lang_label = LANGUAGE_MAP.get(next_lang, next_lang)
                                prompt_note = (
                                    "Please auto-detect whatever language I speak next and reply in that same language while keeping all prior context."
                                    if next_lang == "auto"
                                    else f"Please switch to speaking and responding in {lang_label} from now on while keeping all prior conversation context."
                                )
                                await session.send_client_content(
                                    turns=types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(text=f"[System Language Switch Instruction: {prompt_note}]")],
                                    ),
                                    turn_complete=False,
                                )
                                await websocket.send_json({"type": "language_updated", "language": next_lang})
                            elif ctype == "text":
                                text_turn = str(ctrl.get("text") or "").strip()
                                if text_turn:
                                    await session.send_client_content(
                                        turns=types.Content(role="user", parts=[types.Part.from_text(text=text_turn)]),
                                        turn_complete=True,
                                    )
                            elif ctype == "stop":
                                stop_event.set()
                                break
                except WebSocketDisconnect:
                    stop_event.set()

            async def gemini_to_client() -> None:
                try:
                    async for server_msg in session.receive():
                        if stop_event.is_set():
                            break
                        sc = getattr(server_msg, "server_content", None)
                        if not sc:
                            continue

                        in_tr = getattr(sc, "input_transcription", None)
                        if in_tr and getattr(in_tr, "text", None):
                            user_transcript_buf.append(in_tr.text)
                            await websocket.send_json(
                                {
                                    "type": "input_transcript",
                                    "text": in_tr.text,
                                    "finished": bool(getattr(in_tr, "finished", False)),
                                }
                            )

                        out_tr = getattr(sc, "output_transcription", None)
                        if out_tr and getattr(out_tr, "text", None):
                            model_transcript_buf.append(out_tr.text)
                            await websocket.send_json(
                                {
                                    "type": "output_transcript",
                                    "text": out_tr.text,
                                    "finished": bool(getattr(out_tr, "finished", False)),
                                }
                            )

                        if getattr(sc, "interrupted", False):
                            await websocket.send_json({"type": "interrupted"})

                        mt = getattr(sc, "model_turn", None)
                        if mt and getattr(mt, "parts", None):
                            for part in mt.parts:
                                inline = getattr(part, "inline_data", None)
                                if inline and getattr(inline, "data", None):
                                    await websocket.send_bytes(inline.data)

                        if getattr(sc, "turn_complete", False):
                            _flush_voice_turn()
                            await websocket.send_json({"type": "turn_complete"})
                except Exception as exc:
                    if not stop_event.is_set():
                        mapped = sanitize_gemini_error(exc, api_key)
                        try:
                            await websocket.send_json(
                                {"type": "error", "code": mapped.code, "message": mapped.message}
                            )
                        except Exception:
                            pass
                    stop_event.set()

            c2g = asyncio.create_task(client_to_gemini())
            g2c = asyncio.create_task(gemini_to_client())
            try:
                await asyncio.wait_for(
                    asyncio.gather(c2g, g2c, return_exceptions=True),
                    timeout=float(settings.GEMINI_VOICE_MAX_SESSION_SECONDS),
                )
            except asyncio.TimeoutError:
                stop_event.set()
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "VOICE_SESSION_LIMIT",
                        "message": "Voice session time limit reached. You can start a new session anytime.",
                    }
                )
            finally:
                for task in (c2g, g2c):
                    if not task.done():
                        task.cancel()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        mapped = exc if isinstance(exc, AppError) else sanitize_gemini_error(exc, api_key)
        try:
            await websocket.send_json({"type": "error", "code": mapped.code, "message": mapped.message})
        except Exception:
            pass
    finally:
        _flush_voice_turn()
        db.close()
        try:
            await websocket.close()
        except Exception:
            pass
