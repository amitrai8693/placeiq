from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.models.student import Skill, StudentSkill
from app.models.user import User
from app.schemas.student import SkillOut, StudentSkillIn, StudentSkillOut

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("", response_model=List[SkillOut])
def list_skills(
    q: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(Skill)
    if q.strip():
        query = query.filter(Skill.name.ilike(f"%{q.strip()}%"))
    return query.order_by(Skill.category, Skill.name).all()


@router.post("/me", response_model=StudentSkillOut, status_code=201)
def upsert_my_skill(
    payload: StudentSkillIn,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    skill = db.query(Skill).filter(Skill.id == payload.skill_id).first()
    if not skill:
        raise AppError(404, "SKILL_NOT_FOUND", "Skill does not exist")

    existing = (
        db.query(StudentSkill)
        .filter(StudentSkill.student_id == current_user.id, StudentSkill.skill_id == payload.skill_id)
        .first()
    )
    if existing:
        existing.level = payload.level
        db.commit()
        db.refresh(existing)
        return StudentSkillOut(
            id=existing.id,
            skill_id=skill.id,
            skill_name=skill.name,
            category=skill.category,
            level=existing.level,
        )

    item = StudentSkill(student_id=current_user.id, skill_id=payload.skill_id, level=payload.level)
    db.add(item)
    db.commit()
    db.refresh(item)
    return StudentSkillOut(
        id=item.id,
        skill_id=skill.id,
        skill_name=skill.name,
        category=skill.category,
        level=item.level,
    )


@router.delete("/me/{skill_id}", status_code=204)
def delete_my_skill(
    skill_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    item = (
        db.query(StudentSkill)
        .filter(StudentSkill.student_id == current_user.id, StudentSkill.skill_id == skill_id)
        .first()
    )
    if not item:
        raise AppError(404, "SKILL_NOT_ASSIGNED", "Skill not found on student profile")
    db.delete(item)
    db.commit()
