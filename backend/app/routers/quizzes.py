from typing import Dict, List
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.models.platform import Question, Quiz, QuizAttempt
from app.models.student import Student
from app.models.user import User

router = APIRouter(prefix="/quizzes", tags=["quizzes"])


class SubmitQuizRequest(BaseModel):
    answers: List[int]
    time_taken: int = 120


@router.get("")
def list_quizzes(
    category: str = Query(default=""),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Quiz)
    if category.strip():
        q = q.filter(Quiz.category == category.strip())
    quizzes = q.order_by(Quiz.category, Quiz.id).all()
    return [
        {
            "id": qz.id,
            "category": qz.category,
            "title": qz.title,
            "question_count": db.query(Question).filter(Question.quiz_id == qz.id).count(),
        }
        for qz in quizzes
    ]


@router.get("/stats/me")
def my_quiz_stats(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    attempts = (
        db.query(QuizAttempt, Quiz)
        .join(Quiz, QuizAttempt.quiz_id == Quiz.id)
        .filter(QuizAttempt.student_id == current_user.id)
        .order_by(QuizAttempt.created_at.desc())
        .all()
    )
    by_cat: Dict[str, List[float]] = {}
    for att, qz in attempts:
        by_cat.setdefault(qz.category, []).append(att.score)

    category_accuracy = [
        {
            "category": cat,
            "avg_score": round(sum(scores) / len(scores), 1),
            "attempts": len(scores),
        }
        for cat, scores in by_cat.items()
    ]

    lb_rows = (
        db.query(
            QuizAttempt.student_id,
            User.name,
            Student.roll_no,
            Student.branch,
            func.avg(QuizAttempt.score).label("avg_score"),
            func.count(QuizAttempt.id).label("attempts"),
        )
        .join(User, QuizAttempt.student_id == User.id)
        .join(Student, QuizAttempt.student_id == Student.user_id)
        .group_by(QuizAttempt.student_id, User.name, Student.roll_no, Student.branch)
        .order_by(func.avg(QuizAttempt.score).desc())
        .limit(15)
        .all()
    )

    leaderboard = [
        {
            "rank": idx,
            "student_id": r.student_id,
            "name": r.name,
            "roll_no": r.roll_no,
            "branch": r.branch,
            "avg_score": round(float(r.avg_score), 1),
            "attempts": int(r.attempts),
        }
        for idx, r in enumerate(lb_rows, start=1)
    ]

    return {
        "recent_attempts": [
            {
                "id": att.id,
                "quiz_id": qz.id,
                "quiz_title": qz.title,
                "category": qz.category,
                "score": att.score,
                "time_taken": att.time_taken,
                "created_at": att.created_at.isoformat(),
            }
            for att, qz in attempts[:10]
        ],
        "category_accuracy": category_accuracy,
        "leaderboard": leaderboard,
    }


@router.get("/{quiz_id}")
def get_quiz_questions(
    quiz_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not qz:
        raise AppError(404, "QUIZ_NOT_FOUND", "Quiz not found")
    questions = db.query(Question).filter(Question.quiz_id == quiz_id).order_by(Question.id).limit(10).all()
    return {
        "id": qz.id,
        "category": qz.category,
        "title": qz.title,
        "questions": [
            {
                "id": q.id,
                "text": q.text,
                "options": q.options,
                "difficulty": q.difficulty,
            }
            for q in questions
        ],
    }


@router.post("/{quiz_id}/submit")
def submit_quiz(
    quiz_id: int,
    payload: SubmitQuizRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    qz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not qz:
        raise AppError(404, "QUIZ_NOT_FOUND", "Quiz not found")
    questions = db.query(Question).filter(Question.quiz_id == quiz_id).order_by(Question.id).limit(10).all()
    if not questions:
        raise AppError(400, "EMPTY_QUIZ", "Quiz has no questions")

    correct_count = 0
    review = []
    for idx, q in enumerate(questions):
        chosen = payload.answers[idx] if idx < len(payload.answers) else -1
        is_correct = chosen == q.correct_index
        if is_correct:
            correct_count += 1
        review.append({
            "question_id": q.id,
            "text": q.text,
            "chosen_index": chosen,
            "correct_index": q.correct_index,
            "is_correct": is_correct,
            "explanation": q.explanation,
            "options": q.options,
        })

    score = round((correct_count / len(questions)) * 100, 1)
    att = QuizAttempt(
        student_id=current_user.id,
        quiz_id=quiz_id,
        score=score,
        time_taken=payload.time_taken,
        answers=payload.answers,
    )
    db.add(att)
    db.commit()
    db.refresh(att)

    return {
        "attempt_id": att.id,
        "quiz_id": quiz_id,
        "score": score,
        "correct_count": correct_count,
        "total_questions": len(questions),
        "review": review,
    }
