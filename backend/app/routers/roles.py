from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.models.platform import RoleCatalog
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User

router = APIRouter(prefix="/roles", tags=["roles-skill-gap"])


@router.get("")
def list_roles(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    roles = db.query(RoleCatalog).order_by(RoleCatalog.name).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "required_skills": r.required_skills,
            "avg_salary_lpa": r.avg_salary_lpa,
            "description": r.description,
        }
        for r in roles
    ]


@router.get("/skill-gap")
def get_skill_gap(
    role_id: Optional[int] = Query(default=None),
    role_name: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")

    role = None
    if role_id:
        role = db.query(RoleCatalog).filter(RoleCatalog.id == role_id).first()
    elif role_name:
        role = db.query(RoleCatalog).filter(RoleCatalog.name.ilike(f"%{role_name}%")).first()
    if not role and student.target_role:
        role = db.query(RoleCatalog).filter(RoleCatalog.name.ilike(f"%{student.target_role}%")).first()
    if not role:
        role = db.query(RoleCatalog).first()
    if not role:
        raise AppError(404, "ROLE_NOT_FOUND", "No roles configured in catalog")

    student_skills = (
        db.query(StudentSkill, Skill)
        .join(Skill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == student.user_id)
        .all()
    )
    skill_map = {sk.name.lower(): ss.level for ss, sk in student_skills}

    target_level = 4
    items = []
    radar = []
    have_cnt = 0
    partial_cnt = 0
    missing_cnt = 0

    for req in role.required_skills or []:
        cur = skill_map.get(req.lower(), 0)
        if cur >= 3:
            status = "have"
            priority = "Low"
            have_cnt += 1
        elif cur >= 1:
            status = "partial"
            priority = "Medium"
            partial_cnt += 1
        else:
            status = "missing"
            priority = "High"
            missing_cnt += 1

        items.append({
            "skill": req,
            "current_level": cur,
            "target_level": target_level,
            "status": status,
            "priority": priority,
        })
        radar.append({
            "skill": req,
            "current": cur,
            "required": target_level,
        })

    readiness = round(((have_cnt + 0.5 * partial_cnt) / max(1, len(items))) * 100, 1)

    return {
        "role": {
            "id": role.id,
            "name": role.name,
            "avg_salary_lpa": role.avg_salary_lpa,
            "description": role.description,
        },
        "readiness_pct": readiness,
        "summary": {"have": have_cnt, "partial": partial_cnt, "missing": missing_cnt},
        "items": items,
        "radar": radar,
    }
