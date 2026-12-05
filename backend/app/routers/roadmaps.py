from typing import Dict, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import Roadmap, RoleCatalog
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User

router = APIRouter(prefix="/roadmaps", tags=["roadmaps"])

RESOURCE_MAP: Dict[str, List[Dict[str, str]]] = {
    "Python": [{"title": "Official Python Tutorial", "url": "https://docs.python.org/3/tutorial/"}],
    "React": [{"title": "React Official Learn Docs", "url": "https://react.dev/learn"}],
    "TypeScript": [{"title": "TypeScript Handbook", "url": "https://www.typescriptlang.org/docs/handbook/"}],
    "Data Structures & Algorithms": [{"title": "NeetCode Practice Roadmap", "url": "https://neetcode.io/roadmap"}],
    "SQL": [{"title": "PostgreSQL Tutorial & Exercises", "url": "https://pgexercises.com/"}],
    "PostgreSQL": [{"title": "PostgreSQL Documentation", "url": "https://www.postgresql.org/docs/"}],
    "FastAPI": [{"title": "FastAPI Official User Guide", "url": "https://fastapi.tiangolo.com/tutorial/"}],
    "Docker": [{"title": "Docker Get Started Guide", "url": "https://docs.docker.com/get-started/"}],
    "System Design": [{"title": "System Design Primer (GitHub)", "url": "https://github.com/donnemartin/system-design-primer"}],
    "Machine Learning": [{"title": "Google ML Crash Course", "url": "https://developers.google.com/machine-learning/crash-course"}],
    "AWS": [{"title": "AWS Skill Builder Free Tier", "url": "https://explore.skillbuilder.aws/"}],
}


class GenerateRoadmapRequest(BaseModel):
    role_id: Optional[int] = None
    target_role: Optional[str] = None


class TaskStatusRequest(BaseModel):
    task_id: str
    status: str  # pending | completed | skipped


def build_plan_for_role(role: RoleCatalog, skill_map: Dict[str, int]) -> List[Dict]:
    gaps = []
    for req in role.required_skills or []:
        cur = skill_map.get(req.lower(), 0)
        if cur < 3:
            gaps.append((req, cur, "High" if cur == 0 else "Medium"))
    if not gaps:
        gaps = [(s, skill_map.get(s.lower(), 3), "Advanced") for s in (role.required_skills or [])[:4]]

    weeks = []
    for idx, (sk, cur_lvl, prio) in enumerate(gaps[:6], start=1):
        resources = RESOURCE_MAP.get(
            sk,
            [{"title": f"{sk} Free Interactive Track (MDN / Roadmap.sh)", "url": "https://roadmap.sh"}],
        )
        tasks = [
            {
                "id": f"w{idx}-t1",
                "title": f"Core Concepts & Syntax Mastery: {sk}",
                "type": "Study",
                "status": "pending",
            },
            {
                "id": f"w{idx}-t2",
                "title": f"Hands-on Mini-Project using {sk} ({role.name.split()[0]} focus)",
                "type": "Mini-Project",
                "status": "pending",
            },
            {
                "id": f"w{idx}-t3",
                "title": f"Week {idx} Checkpoint: Solve 10 practice questions / mock review",
                "type": "Checkpoint",
                "status": "pending",
            },
        ]
        weeks.append({
            "week": idx,
            "focus_skill": sk,
            "priority": prio,
            "current_level": cur_lvl,
            "mini_project": f"Build & deploy a scoped {sk} module for your {role.name} portfolio.",
            "resources": resources,
            "tasks": tasks,
        })
    return weeks


def compute_progress(plan: List[Dict]) -> Dict:
    total = sum(len(w.get("tasks", [])) for w in plan)
    completed = sum(1 for w in plan for t in w.get("tasks", []) if t.get("status") == "completed")
    skipped = sum(1 for w in plan for t in w.get("tasks", []) if t.get("status") == "skipped")
    pct = round((completed / max(1, total - skipped)) * 100, 1) if total > skipped else 100.0
    return {
        "total_tasks": total,
        "completed": completed,
        "skipped": skipped,
        "completion_pct": min(100.0, pct),
    }


@router.get("/me")
def get_my_roadmap(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    roadmap = (
        db.query(Roadmap)
        .filter(Roadmap.student_id == current_user.id)
        .order_by(Roadmap.id.desc())
        .first()
    )
    if not roadmap:
        return None
    return {
        "id": roadmap.id,
        "target_role": roadmap.target_role,
        "plan": roadmap.plan,
        "progress": roadmap.progress,
    }


@router.post("/generate")
def generate_roadmap(
    payload: GenerateRoadmapRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")

    role = None
    if payload.role_id:
        role = db.query(RoleCatalog).filter(RoleCatalog.id == payload.role_id).first()
    elif payload.target_role:
        role = db.query(RoleCatalog).filter(RoleCatalog.name.ilike(f"%{payload.target_role}%")).first()
    if not role:
        role = db.query(RoleCatalog).filter(RoleCatalog.name.ilike(f"%{student.target_role}%")).first() or db.query(RoleCatalog).first()
    if not role:
        raise AppError(404, "ROLE_NOT_FOUND", "Role catalog is empty")

    student_skills = (
        db.query(StudentSkill, Skill)
        .join(Skill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == student.user_id)
        .all()
    )
    skill_map = {sk.name.lower(): ss.level for ss, sk in student_skills}
    plan = build_plan_for_role(role, skill_map)
    progress = compute_progress(plan)

    existing = db.query(Roadmap).filter(Roadmap.student_id == student.user_id).first()
    if existing:
        existing.target_role = role.name
        existing.plan = plan
        existing.progress = progress
        db.commit()
        db.refresh(existing)
        roadmap = existing
    else:
        roadmap = Roadmap(
            student_id=student.user_id,
            target_role=role.name,
            plan=plan,
            progress=progress,
        )
        db.add(roadmap)
        db.commit()
        db.refresh(roadmap)

    return {
        "id": roadmap.id,
        "target_role": roadmap.target_role,
        "plan": roadmap.plan,
        "progress": roadmap.progress,
    }


@router.patch("/{roadmap_id}/tasks")
def update_roadmap_task(
    roadmap_id: int,
    payload: TaskStatusRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("pending", "completed", "skipped"):
        raise AppError(400, "INVALID_STATUS", "Task status must be pending, completed, or skipped")

    roadmap = (
        db.query(Roadmap)
        .filter(Roadmap.id == roadmap_id, Roadmap.student_id == current_user.id)
        .first()
    )
    if not roadmap:
        raise AppError(404, "ROADMAP_NOT_FOUND", "Roadmap not found")

    updated_plan = []
    found = False
    for week in roadmap.plan:
        new_week = dict(week)
        new_tasks = []
        for t in week.get("tasks", []):
            nt = dict(t)
            if nt.get("id") == payload.task_id:
                nt["status"] = payload.status
                found = True
            new_tasks.append(nt)
        new_week["tasks"] = new_tasks
        # Adaptive adjustment: mark week focus priority dynamically if tasks skipped
        if any(t["status"] == "skipped" for t in new_tasks):
            new_week["adapted_note"] = "Adjusted: skipped task shifted to self-paced revision backlog."
        elif all(t["status"] == "completed" for t in new_tasks):
            new_week["adapted_note"] = "Week mastered! Ready for next role skill."
        else:
            new_week.pop("adapted_note", None)
        updated_plan.append(new_week)

    if not found:
        raise AppError(404, "TASK_NOT_FOUND", "Task ID not found in roadmap")

    roadmap.plan = updated_plan
    roadmap.progress = compute_progress(updated_plan)
    db.commit()
    db.refresh(roadmap)

    return {
        "id": roadmap.id,
        "target_role": roadmap.target_role,
        "plan": roadmap.plan,
        "progress": roadmap.progress,
    }
