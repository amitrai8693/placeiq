import asyncio
import json
import os
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Student, User  # noqa: E402
from app.services import ai_service  # noqa: E402
from scripts.seed import seed as run_seed  # noqa: E402


@pytest.fixture(scope="module")
def client():
    assert "test_placeiq_pytest.db" in str(engine.url)
    Base.metadata.create_all(bind=engine)
    run_seed()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    test_db = os.path.join(BACKEND_DIR, "test_placeiq_pytest.db")
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except OSError:
            pass


def _register_and_login_student(_client: TestClient) -> str:
    email = "coach.student@gmail.com"
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                name="Coach Test Student",
                email=email,
                password_hash=hash_password("CoachPass123"),
                role="STUDENT",
                status="ACTIVE",
                is_active=True,
                token_version=1,
            )
            db.add(user)
            db.flush()
            db.add(
                Student(
                    user_id=user.id,
                    roll_no="9901",
                    display_name="Coach Test Student",
                    program="MCA",
                    year="FY",
                    batch_division="A",
                    branch="MCA",
                    profile_claimed=True,
                )
            )
            db.commit()
            db.refresh(user)
        return create_access_token(str(user.id), user.role, token_version=user.token_version)
    finally:
        db.close()


def test_coach_requires_real_gemini_key_and_reports_status(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    tok = _register_and_login_student(client)
    headers = {"Authorization": f"Bearer {tok}"}

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service.get_settings(), "GEMINI_API_KEY", "", raising=False)
    ai_service._MODEL_DISCOVERY_CACHE.clear()

    st = client.get("/api/v1/chat/status", headers=headers)
    assert st.status_code == 200
    assert st.json()["configured"] is False
    codes = [item["code"] for item in st.json()["supported_languages"]]
    assert codes[:5] == ["auto", "en", "hi", "mr", "hinglish"]

    # Missing key returns clean 503 GEMINI_NOT_CONFIGURED (no fake/mock fallback)
    r_msg = client.post("/api/v1/chat/message", headers=headers, json={"message": "Help with my resume", "language": "auto"})
    assert r_msg.status_code == 503
    assert r_msg.json()["code"] == "GEMINI_NOT_CONFIGURED"

    r_stream = client.post("/api/v1/chat/stream", headers=headers, json={"message": "Help with my resume", "language": "auto"})
    assert r_stream.status_code == 503
    assert r_stream.json()["code"] == "GEMINI_NOT_CONFIGURED"

    r_live = client.post("/api/v1/chat/live/session", headers=headers, json={"language": "auto"})
    assert r_live.status_code == 503
    assert r_live.json()["code"] == "GEMINI_NOT_CONFIGURED"


def test_multilingual_chat_history_personalization_and_error_mapping(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    tok = _register_and_login_student(client)
    headers = {"Authorization": f"Bearer {tok}"}

    client.put(
        "/api/v1/students/me",
        headers=headers,
        json={"cgpa": 8.75, "target_role": "Backend Python Engineer", "branch": "MCA"},
    )
    client.post(
        "/api/v1/projects",
        headers=headers,
        json={"title": "Campus Placement Tracker", "description": "FastAPI + React", "tech_stack": "Python, FastAPI"},
    )
    client.delete("/api/v1/chat/history", headers=headers)

    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-do-not-leak")
    ai_service._MODEL_DISCOVERY_CACHE.clear()

    captured_calls = []

    class FakeAsyncModels:
        async def generate_content(self, *, model, contents, config):
            captured_calls.append({"model": model, "contents": contents, "config": config})
            idx = len(captured_calls)
            if idx == 1:
                return SimpleNamespace(text="Aapka CGPA **8.75** hai aur Campus Placement Tracker project strong hai!")
            return SimpleNamespace(text="तुमच्या **Backend Python Engineer** रोलसाठी FastAPI आणि SQL वर लक्ष द्या.")

        async def generate_content_stream(self, *, model, contents, config):
            captured_calls.append({"model": model, "contents": contents, "config": config})

            async def _gen():
                yield SimpleNamespace(text="Sure! ")
                yield SimpleNamespace(text="With CGPA 8.75, focus on system design and mock interviews.")

            return _gen()

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=FakeAsyncModels()))
    monkeypatch.setattr(ai_service, "create_genai_client", lambda *_a, **_kw: fake_client)

    async def fake_resolve(_api_key=None):
        return {
            "configured": True,
            "text_model": "gemini-2.5-flash",
            "live_model": "gemini-3.1-flash-live-preview",
            "voice_supported": True,
            "discovered": True,
        }

    monkeypatch.setattr(ai_service, "resolve_gemini_models", fake_resolve)
    from app.routers import chat as chat_router

    monkeypatch.setattr(chat_router, "resolve_gemini_models", fake_resolve)

    # Turn 1: Hinglish input with Auto Detect
    r1 = client.post(
        "/api/v1/chat/message",
        headers=headers,
        json={"message": "Mera placement prep kaisa chal raha hai?", "language": "auto"},
    )
    assert r1.status_code == 200
    assert "8.75" in r1.json()["reply"]
    assert "AUTO DETECT" in captured_calls[0]["config"].system_instruction
    assert "Campus Placement Tracker" in captured_calls[0]["config"].system_instruction

    # Turn 2: Switch language to Marathi — prior turn context must be passed to Gemini
    r2 = client.post(
        "/api/v1/chat/message",
        headers=headers,
        json={"message": "पुढची तयारी कशी करू?", "language": "mr"},
    )
    assert r2.status_code == 200
    assert "Marathi" in captured_calls[1]["config"].system_instruction
    assert len(captured_calls[1]["contents"]) == 3  # prior user + prior assistant + new user

    # Turn 3: Streaming endpoint with language switch to English
    r3 = client.post(
        "/api/v1/chat/stream",
        headers=headers,
        json={"message": "Summarize my next steps in English", "language": "en"},
    )
    assert r3.status_code == 200
    assert "With CGPA 8.75" in r3.text
    assert len(captured_calls[2]["contents"]) == 5

    # History contains all 6 persisted messages
    hist = client.get("/api/v1/chat/history", headers=headers).json()
    assert len(hist) == 6

    # Error sanitization: quota error never leaks API key
    class FailingModels:
        async def generate_content(self, **_kwargs):
            raise RuntimeError("429 RESOURCE_EXHAUSTED for key test-secret-key-do-not-leak")

    monkeypatch.setattr(
        ai_service,
        "create_genai_client",
        lambda *_a, **_kw: SimpleNamespace(aio=SimpleNamespace(models=FailingModels())),
    )
    r_err = client.post("/api/v1/chat/message", headers=headers, json={"message": "Test quota", "language": "en"})
    assert r_err.status_code == 429
    assert r_err.json()["code"] == "GEMINI_QUOTA_EXCEEDED"
    assert "test-secret-key-do-not-leak" not in r_err.text


def test_live_voice_session_security_and_websocket_relay(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    tok = _register_and_login_student(client)
    headers = {"Authorization": f"Bearer {tok}"}

    monkeypatch.setenv("GEMINI_API_KEY", "secret-live-key-never-expose")
    ai_service._MODEL_DISCOVERY_CACHE.clear()

    async def fake_resolve(_api_key=None):
        return {
            "configured": True,
            "text_model": "gemini-2.5-flash",
            "live_model": "gemini-3.1-flash-live-preview",
            "voice_supported": True,
            "discovered": True,
        }

    from app.routers import chat as chat_router

    monkeypatch.setattr(chat_router, "resolve_gemini_models", fake_resolve)
    monkeypatch.setattr(ai_service, "resolve_gemini_models", fake_resolve)

    # Create short-lived voice session token (permanent API key must NOT appear)
    sess_res = client.post("/api/v1/chat/live/session", headers=headers, json={"language": "hi"})
    assert sess_res.status_code == 200
    sess_data = sess_res.json()
    assert "secret-live-key-never-expose" not in json.dumps(sess_data)
    assert sess_data["model"] == "gemini-3.1-flash-live-preview"
    ws_token = sess_data["session_token"]

    # Reject invalid token
    with client.websocket_connect("/api/v1/chat/live/ws?token=invalid-token") as ws_bad:
        err_msg = ws_bad.receive_json()
        assert err_msg["type"] == "error"
        assert err_msg["code"] == "VOICE_AUTH_ERROR"

    # Mock Gemini Live AsyncSession
    sent_audio = []
    sent_controls = []

    class FakeLiveSession:
        async def send_realtime_input(self, **kwargs):
            sent_audio.append(kwargs)

        async def send_client_content(self, **kwargs):
            sent_controls.append(kwargs)

        async def receive(self):
            yield SimpleNamespace(
                server_content=SimpleNamespace(
                    input_transcription=SimpleNamespace(text="Namaste coach, mera resume check karo", finished=True),
                    output_transcription=None,
                    interrupted=False,
                    model_turn=None,
                    turn_complete=False,
                )
            )
            yield SimpleNamespace(
                server_content=SimpleNamespace(
                    input_transcription=None,
                    output_transcription=SimpleNamespace(text="Bilkul! Aapka resume dekhte hain.", finished=True),
                    interrupted=False,
                    model_turn=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x01\x02\x03\x04"))]),
                    turn_complete=True,
                )
            )
            await asyncio.sleep(0.1)

    class FakeLiveCtx:
        async def __aenter__(self):
            return FakeLiveSession()

        async def __aexit__(self, *_args):
            return False

    fake_live_client = SimpleNamespace(aio=SimpleNamespace(live=SimpleNamespace(connect=lambda **_kw: FakeLiveCtx())))
    monkeypatch.setattr(chat_router, "create_genai_client", lambda *_a, **_kw: fake_live_client)

    client.delete("/api/v1/chat/history", headers=headers)

    with client.websocket_connect(f"/api/v1/chat/live/ws?token={ws_token}") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready"
        assert ready["language"] == "hi"

        # Send PCM audio + mid-call language switch
        ws.send_bytes(b"\x00\x01" * 160)
        ws.send_json({"type": "language", "language": "hinglish"})

        events = []
        audio_frames = []
        for _ in range(6):
            msg = ws.receive()
            if "bytes" in msg and msg["bytes"] is not None:
                audio_frames.append(msg["bytes"])
            elif "text" in msg and msg["text"] is not None:
                parsed = json.loads(msg["text"])
                events.append(parsed)
                if parsed.get("type") == "turn_complete":
                    break

        ws.send_json({"type": "stop"})

    assert b"\x01\x02\x03\x04" in audio_frames
    assert any(e.get("type") == "input_transcript" for e in events)
    assert any(e.get("type") == "output_transcript" for e in events)
    assert len(sent_audio) >= 1
    assert len(sent_controls) >= 1

    # Single-use token cannot be reused
    with client.websocket_connect(f"/api/v1/chat/live/ws?token={ws_token}") as ws_reuse:
        reuse_err = ws_reuse.receive_json()
        assert reuse_err["code"] == "VOICE_AUTH_ERROR"

    # Voice transcript turn was persisted into unified ChatMessage history
    hist = client.get("/api/v1/chat/history", headers=headers).json()
    assert any("Namaste coach" in m["content"] for m in hist)
    assert any("Bilkul!" in m["content"] for m in hist)


def test_mock_interview_multilingual_transcription_eval_and_guards(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    tok = _register_and_login_student(client)
    headers = {"Authorization": f"Bearer {tok}"}

    monkeypatch.setenv("GEMINI_API_KEY", "secret-interview-key")
    ai_service._MODEL_DISCOVERY_CACHE.clear()

    async def fake_resolve(_api_key=None):
        return {
            "configured": True,
            "text_model": "gemini-3.5-flash",
            "live_model": "gemini-3.1-flash-live-preview",
            "voice_supported": True,
            "discovered": True,
        }

    monkeypatch.setattr(ai_service, "resolve_gemini_models", fake_resolve)

    eval_prompts = []

    class FakeInterviewModels:
        async def generate_content(self, *, model, contents, config=None):
            # Question generation
            if isinstance(contents, str) and "Return ONLY a JSON array of 4 objects" in contents:
                return SimpleNamespace(
                    text=json.dumps(
                        [
                            {"category": "Technical", "question": "Explain REST vs GraphQL."},
                            {"category": "Technical", "question": "How do database indexes work?"},
                            {"category": "Behavioral", "question": "Tell me about a tough bug you fixed."},
                            {"category": "HR", "question": "Why do you want to join this company?"},
                        ]
                    )
                )
            # Audio transcription
            if isinstance(contents, list):
                part_bytes = getattr(getattr(contents[0], "inline_data", None), "data", b"")
                prompt_str = str(contents[1])
                if part_bytes == b"NOISE_ONLY" * 40:
                    return SimpleNamespace(text='{"transcript": "", "detected_language": "none"}')
                if "Hinglish" in prompt_str:
                    return SimpleNamespace(text='{"transcript": "REST uses resource endpoints while GraphQL uses a single query schema.", "detected_language": "hinglish"}')
                if "Hindi" in prompt_str:
                    return SimpleNamespace(text='{"transcript": "मैंने अपने प्रोजेक्ट में FastAPI और PostgreSQL इस्तेमाल किया।", "detected_language": "hi"}')
                return SimpleNamespace(text='{"transcript": "REST uses resource endpoints while GraphQL uses a single query schema.", "detected_language": "en"}')
            # Answer evaluation
            eval_prompts.append(str(contents))
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "score": 8.5,
                        "strengths": ["Clear explanation with accurate trade-offs.", "Good practical focus."],
                        "improvements": ["Add a concrete latency or payload example.", "Mention caching behavior."],
                        "sample_answer": "REST fits cacheable resource APIs while GraphQL avoids over-fetching for complex UIs.",
                        "follow_up_question": "How would you handle N+1 queries in GraphQL?",
                    }
                )
            )

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=FakeInterviewModels()))
    monkeypatch.setattr(ai_service, "create_genai_client", lambda *_a, **_kw: fake_client)

    # 1. Start interview in Hinglish
    start_res = client.post(
        "/api/v1/interviews/start",
        headers=headers,
        json={"role": "Backend Engineer", "difficulty": "Medium", "language": "hinglish"},
    )
    assert start_res.status_code == 201, start_res.text
    sess = start_res.json()
    assert len(sess["transcript"]) == 4
    assert sess["feedback"]["language"] == "hinglish"
    interview_id = sess["id"]

    # 2. Empty audio rejected with 400 EMPTY_AUDIO
    empty_up = client.post(
        "/api/v1/interviews/transcribe",
        headers=headers,
        files={"audio": ("empty.webm", b"", "audio/webm")},
        data={"language": "auto", "question": "Explain REST vs GraphQL."},
    )
    assert empty_up.status_code == 400
    assert empty_up.json()["code"] == "EMPTY_AUDIO"

    # 3. Gemini audio transcription fallback (Hindi + Hinglish + noisy silence)
    tr_ok = client.post(
        "/api/v1/interviews/transcribe",
        headers=headers,
        files={"audio": ("ans.webm", b"WEBM_FAKE_BYTES" * 40, "audio/webm")},
        data={"language": "hinglish", "question": "Explain REST vs GraphQL."},
    )
    assert tr_ok.status_code == 200
    assert "GraphQL" in tr_ok.json()["transcript"]

    tr_hi = client.post(
        "/api/v1/interviews/transcribe",
        headers=headers,
        files={"audio": ("hi.webm", b"WEBM_FAKE_BYTES" * 40, "audio/webm")},
        data={"language": "hi", "question": "How do database indexes work?"},
    )
    assert tr_hi.status_code == 200
    assert "FastAPI" in tr_hi.json()["transcript"]

    tr_noise = client.post(
        "/api/v1/interviews/transcribe",
        headers=headers,
        files={"audio": ("noise.webm", b"NOISE_ONLY" * 40, "audio/webm")},
        data={"language": "auto", "question": "Explain REST vs GraphQL."},
    )
    assert tr_noise.status_code == 200
    assert tr_noise.json()["transcript"] == ""

    # 4. Empty/too-short answer rejected with 400 EMPTY_ANSWER
    short_res = client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=headers,
        json={"question_index": 0, "answer": "   ok  "},
    )
    assert short_res.status_code == 400
    assert short_res.json()["code"] == "EMPTY_ANSWER"

    # 5. Submit spoken/edited answer for Q1 -> gets evaluation + follow_up_question
    ans0 = client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=headers,
        json={"question_index": 0, "answer": tr_ok.json()["transcript"], "language": "hinglish"},
    )
    assert ans0.status_code == 200
    d0 = ans0.json()
    assert d0["transcript"][0]["evaluation"]["score"] == 8.5
    assert "N+1 queries" in d0["transcript"][0]["evaluation"]["follow_up_question"]
    assert d0["transcript"][1]["answer"] is None

    # 6. Duplicate submission on Q1 blocked with 409 ALREADY_ANSWERED
    dup0 = client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=headers,
        json={"question_index": 0, "answer": "Duplicate attempt on already answered question"},
    )
    assert dup0.status_code == 409
    assert dup0.json()["code"] == "ALREADY_ANSWERED"

    # 7. Submit Q2 in Hindi -> prior Q1 context passed to Gemini evaluator
    ans1 = client.post(
        f"/api/v1/interviews/{interview_id}/answer",
        headers=headers,
        json={"question_index": 1, "answer": tr_hi.json()["transcript"], "language": "hi"},
    )
    assert ans1.status_code == 200
    assert "Previous Interview Context" in eval_prompts[-1]
    assert "Explain REST vs GraphQL" in eval_prompts[-1]


def test_gemini_503_high_demand_automatic_model_fallback_and_clean_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    tok = _register_and_login_student(client)
    headers = {"Authorization": f"Bearer {tok}"}

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-fallback-503")
    ai_service._MODEL_DISCOVERY_CACHE.clear()

    async def fake_resolve(_api_key=None):
        return {
            "configured": True,
            "text_model": "gemini-3.5-flash",
            "text_candidates": ["gemini-3.5-flash", "gemini-2.5-flash"],
            "live_model": "gemini-3.1-flash-live-preview",
            "voice_supported": True,
            "discovered": True,
        }

    monkeypatch.setattr(ai_service, "resolve_gemini_models", fake_resolve)

    tried_models = []

    class FallbackFakeModels:
        async def generate_content(self, *, model, contents, config=None):
            tried_models.append(("sync", model))
            if model == "gemini-3.5-flash":
                raise RuntimeError(
                    "503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand.', 'status': 'UNAVAILABLE'}}"
                )
            return SimpleNamespace(text="Fallback reply ready for placements!")

        async def generate_content_stream(self, *, model, contents, config=None):
            tried_models.append(("stream", model))
            if model == "gemini-3.5-flash":
                raise RuntimeError("503 UNAVAILABLE. Spikes in demand are usually temporary.")

            async def _gen():
                yield SimpleNamespace(text="Streamed via fallback model.")

            return _gen()

    monkeypatch.setattr(
        ai_service,
        "create_genai_client",
        lambda *_a, **_kw: SimpleNamespace(aio=SimpleNamespace(models=FallbackFakeModels())),
    )

    # Non-stream fails over cleanly from 503 primary -> fallback Flash model
    r_msg = client.post("/api/v1/chat/message", headers=headers, json={"message": "Give me an SQL roadmap", "language": "en"})
    assert r_msg.status_code == 200
    assert r_msg.json()["reply"] == "Fallback reply ready for placements!"
    assert r_msg.json()["engine"] == "gemini:gemini-2.5-flash"

    # Stream fails over cleanly before emitting first chunk
    r_stream = client.post("/api/v1/chat/stream", headers=headers, json={"message": "Give me DSA tips", "language": "en"})
    assert r_stream.status_code == 200
    assert "Streamed via fallback model." in r_stream.text
    assert ("stream", "gemini-3.5-flash") in tried_models
    assert ("stream", "gemini-2.5-flash") in tried_models

    # When ALL models return 503 UNAVAILABLE, return clean 503 GEMINI_TEMPORARILY_UNAVAILABLE (no raw dict)
    class AllUnavailableModels:
        async def generate_content_stream(self, **_kwargs):
            raise RuntimeError("503 UNAVAILABLE. {'error': {'code': 503, 'status': 'UNAVAILABLE'}}")

    monkeypatch.setattr(
        ai_service,
        "create_genai_client",
        lambda *_a, **_kw: SimpleNamespace(aio=SimpleNamespace(models=AllUnavailableModels())),
    )
    r_503 = client.post("/api/v1/chat/stream", headers=headers, json={"message": "Test 503", "language": "en"})
    assert r_503.status_code == 503
    assert r_503.json()["code"] == "GEMINI_TEMPORARILY_UNAVAILABLE"
    assert "'error':" not in r_503.json()["message"]
