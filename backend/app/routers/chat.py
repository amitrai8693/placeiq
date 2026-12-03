import time
from collections import defaultdict
from typing import Dict, List
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import ChatMessage, Prediction
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User
from app.services.ai_service import generate_career_chat_reply

router = APIRouter(prefix="/chat", tags=["career-chat"])

# In-memory sliding-window rate limiter: max 20 messages per minute per student
_RATE_BUCKETS: Dict[int, List[float]] = defaultdict(list)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)


@router.get("/history")
def get_chat_history(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.student_id == current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "role": r.role,
            "content": r.content,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/message")
async def send_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    now = time.time()
    recent = [t for t in _RATE_BUCKETS[current_user.id] if now - t < 60]
    if len(recent) >= 20:
        raise AppError(429, "RATE_LIMITED", "Rate limit exceeded (20 messages/minute). Please wait briefly.")
    recent.append(now)
    _RATE_BUCKETS[current_user.id] = recent

    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    skills = [
        r[0]
        for r in db.query(Skill.name)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == current_user.id)
        .all()
    ]
    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.student_id == current_user.id)
        .order_by(Prediction.id.desc())
        .first()
    )

    ctx = {
        "name": current_user.name,
        "branch": student.branch if student else "CSE",
        "cgpa": student.cgpa if student else 0,
        "target_role": student.target_role if student else "Software Engineer",
        "skills": skills,
        "probability": latest_pred.probability if latest_pred else 70.0,
    }

    db.add(ChatMessage(student_id=current_user.id, role="user", content=payload.message.strip()))
    ai_res = await generate_career_chat_reply(payload.message.strip(), ctx)
    db.add(ChatMessage(student_id=current_user.id, role="assistant", content=ai_res["reply"]))
    db.commit()

    return {
        "reply": ai_res["reply"],
        "engine": ai_res["engine"],
        "refused": ai_res["refused"],
    }


@router.post("/stream")
async def stream_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    res = await send_chat_message(payload, current_user, db)
    words = res["reply"].split(" ")

    async def event_stream():
        for w in words:
            yield w + " "

    return StreamingResponse(event_stream(), media_type="text/plain")
