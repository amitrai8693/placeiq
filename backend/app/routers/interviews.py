import time
from collections import defaultdict
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import MockInterview
from app.models.user import User
from app.services.ai_service import (
    LANGUAGE_MAP,
    evaluate_interview_answer,
    generate_interview_questions_with_gemini,
    transcribe_interview_audio,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])

_TRANSCRIBE_BUCKETS: Dict[int, List[float]] = defaultdict(list)
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB safety limit


class StartInterviewRequest(BaseModel):
    role: str = Field(default="Software Development Engineer", min_length=2, max_length=120)
    difficulty: str = Field(default="Medium", max_length=32)
    language: str = Field(default="auto", max_length=32)


class AnswerRequest(BaseModel):
    question_index: int
    answer: str
    language: Optional[str] = Field(default=None, max_length=32)


def _norm_lang(raw: Optional[str]) -> str:
    code = (raw or "auto").strip().lower()
    return code if code in LANGUAGE_MAP else "auto"


@router.post("/transcribe")
async def transcribe_spoken_answer(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
    question: str = Form(""),
    current_user: User = Depends(require_roles("STUDENT")),
):
    now = time.time()
    recent = [t for t in _TRANSCRIBE_BUCKETS[current_user.id] if now - t < 60]
    if len(recent) >= 30:
        raise AppError(429, "RATE_LIMITED", "Too many transcription requests. Please wait briefly.")
    recent.append(now)
    _TRANSCRIBE_BUCKETS[current_user.id] = recent

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise AppError(400, "EMPTY_AUDIO", "No audio data captured. Please record again.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise AppError(413, "AUDIO_TOO_LARGE", "Audio clip exceeds 10 MB limit. Please record a shorter answer.")

    return await transcribe_interview_audio(
        audio_bytes,
        audio.content_type or "audio/webm",
        language=_norm_lang(language),
        question=(question or "")[:400],
    )


@router.post("/start", status_code=201)
async def start_interview(
    payload: StartInterviewRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    lang = _norm_lang(payload.language)
    questions = await generate_interview_questions_with_gemini(
        payload.role,
        payload.difficulty,
        language=lang,
    )
    transcript = [
        {
            "index": idx,
            "category": q["category"],
            "question": q["question"],
            "answer": None,
            "evaluation": None,
        }
        for idx, q in enumerate(questions)
    ]
    interview = MockInterview(
        student_id=current_user.id,
        role=payload.role,
        difficulty=payload.difficulty,
        transcript=transcript,
        score=0.0,
        feedback={"status": "in_progress", "language": lang, "category_scores": []},
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return {
        "id": interview.id,
        "role": interview.role,
        "difficulty": interview.difficulty,
        "transcript": interview.transcript,
        "score": interview.score,
        "feedback": interview.feedback,
    }


@router.post("/{interview_id}/answer")
async def submit_interview_answer(
    interview_id: int,
    payload: AnswerRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    interview = (
        db.query(MockInterview)
        .filter(MockInterview.id == interview_id, MockInterview.student_id == current_user.id)
        .first()
    )
    if not interview:
        raise AppError(404, "INTERVIEW_NOT_FOUND", "Mock interview session not found")

    transcript = [dict(item) for item in (interview.transcript or [])]
    if payload.question_index < 0 or payload.question_index >= len(transcript):
        raise AppError(400, "INVALID_INDEX", "Invalid question index")

    clean_answer = " ".join((payload.answer or "").split())
    if len(clean_answer) < 5:
        raise AppError(400, "EMPTY_ANSWER", "Please provide a complete spoken or typed answer before submitting.")

    q_item = transcript[payload.question_index]
    if q_item.get("answer") is not None:
        raise AppError(409, "ALREADY_ANSWERED", "This question has already been answered.")

    session_lang = (interview.feedback or {}).get("language", "auto")
    lang = _norm_lang(payload.language or session_lang)

    eval_res = await evaluate_interview_answer(
        interview.role,
        interview.difficulty,
        q_item["category"],
        q_item["question"],
        clean_answer,
        language=lang,
        prior_turns=transcript[: payload.question_index],
    )
    q_item["answer"] = clean_answer
    q_item["evaluation"] = eval_res
    transcript[payload.question_index] = q_item

    answered = [t for t in transcript if t.get("evaluation")]
    overall = round(sum(t["evaluation"]["score"] for t in answered) / max(1, len(answered)), 1)
    by_cat: Dict[str, List[float]] = {}
    for t in answered:
        by_cat.setdefault(t["category"], []).append(t["evaluation"]["score"])

    category_scores = [
        {"category": cat, "score": round(sum(sc) / len(sc), 1)} for cat, sc in by_cat.items()
    ]
    all_done = len(answered) == len(transcript)

    interview.transcript = transcript
    interview.score = overall
    interview.feedback = {
        "status": "completed" if all_done else "in_progress",
        "language": lang,
        "category_scores": category_scores,
        "summary": (
            f"Completed all {len(transcript)} rounds for {interview.role} with an average score of {overall}/10."
            if all_done
            else f"Answered {len(answered)} of {len(transcript)} questions."
        ),
    }
    db.commit()
    db.refresh(interview)

    return {
        "id": interview.id,
        "role": interview.role,
        "difficulty": interview.difficulty,
        "transcript": interview.transcript,
        "score": interview.score,
        "feedback": interview.feedback,
        "latest_evaluation": eval_res,
    }


@router.get("/history")
def interview_history(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(MockInterview)
        .filter(MockInterview.student_id == current_user.id)
        .order_by(MockInterview.created_at.desc())
        .limit(15)
        .all()
    )
    return [
        {
            "id": r.id,
            "role": r.role,
            "difficulty": r.difficulty,
            "score": r.score,
            "feedback": r.feedback,
            "transcript": r.transcript,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
