from typing import Dict, List
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import MockInterview
from app.models.user import User
from app.services.ai_service import evaluate_interview_answer, get_interview_questions

router = APIRouter(prefix="/interviews", tags=["interviews"])


class StartInterviewRequest(BaseModel):
    role: str = "Software Development Engineer"
    difficulty: str = "Medium"


class AnswerRequest(BaseModel):
    question_index: int
    answer: str


@router.post("/start", status_code=201)
def start_interview(
    payload: StartInterviewRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    questions = get_interview_questions(payload.role, payload.difficulty)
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
        feedback={"status": "in_progress", "category_scores": []},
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

    q_item = transcript[payload.question_index]
    eval_res = await evaluate_interview_answer(
        interview.role,
        interview.difficulty,
        q_item["category"],
        q_item["question"],
        payload.answer,
    )
    q_item["answer"] = payload.answer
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
