from datetime import datetime, timezone
from typing import Dict, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.recruitment import Application, Company, Drive, Job
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User

router = APIRouter(prefix="/jobs", tags=["jobs"])


def evaluate_eligibility(student: Student, job: Job) -> Dict:
    now = datetime.now(timezone.utc)
    deadline = job.deadline
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)

    cgpa_ok = student.cgpa >= job.min_cgpa
    backlogs_ok = student.backlogs <= job.max_backlogs
    allowed = [b.upper() for b in (job.allowed_branches or [])]
    branch_ok = len(allowed) == 0 or student.branch.upper() in allowed
    deadline_ok = now <= deadline and job.status == "open"

    return {
        "eligible": bool(cgpa_ok and backlogs_ok and branch_ok and deadline_ok),
        "rules": [
            {
                "rule": f"Min CGPA {job.min_cgpa}",
                "passed": cgpa_ok,
                "actual": f"{student.cgpa}",
            },
            {
                "rule": f"Max Backlogs {job.max_backlogs}",
                "passed": backlogs_ok,
                "actual": f"{student.backlogs}",
            },
            {
                "rule": f"Branch in {', '.join(allowed) if allowed else 'All'}",
                "passed": branch_ok,
                "actual": student.branch,
            },
            {
                "rule": "Deadline & Open Status",
                "passed": deadline_ok,
                "actual": job.status,
            },
        ],
    }


def compute_job_match(student: Student, student_skills: List[str], job: Job) -> Dict:
    req = list(job.required_skills or [])
    st_set = {s.lower() for s in student_skills}
    matched = [s for s in req if s.lower() in st_set]
    missing = [s for s in req if s.lower() not in st_set]

    skill_ratio = (len(matched) / len(req)) if req else 0.7
    role_bonus = 12.0 if student.target_role and any(
        tok in job.title.lower() for tok in student.target_role.lower().split()
    ) else 0.0
    elig = evaluate_eligibility(student, job)
    elig_bonus = 10.0 if elig["eligible"] else -15.0

    score = round(min(99.0, max(15.0, skill_ratio * 78.0 + role_bonus + elig_bonus)), 1)
    reasons = []
    if matched:
        reasons.append(f"Matched {len(matched)}/{len(req)} skills ({', '.join(matched[:4])})")
    if role_bonus > 0:
        reasons.append(f"Aligns with your target role ({student.target_role})")
    if elig["eligible"]:
        reasons.append("Meets all CGPA, backlog, and branch rules")
    else:
        reasons.append("Ineligible on one or more drive criteria")

    return {
        "match_score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "why_matches": " · ".join(reasons),
        "eligibility": elig,
    }


@router.get("/recommended")
def list_recommended_jobs(
    q: str = Query(default=""),
    only_eligible: bool = Query(default=False),
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")

    skill_rows = (
        db.query(Skill.name)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == student.user_id)
        .all()
    )
    student_skills = [r[0] for r in skill_rows]

    applied_map = {
        app.job_id: app.status
        for app in db.query(Application).filter(Application.student_id == student.user_id).all()
    }

    rows = (
        db.query(Job, Company)
        .join(Company, Job.company_id == Company.id)
        .filter(Job.status == "open")
        .all()
    )

    drive_by_job = {d.job_id: d for d in db.query(Drive).all()}

    results = []
    q_low = q.strip().lower()
    for job, comp in rows:
        if q_low and q_low not in job.title.lower() and q_low not in comp.name.lower() and not any(
            q_low in s.lower() for s in (job.required_skills or [])
        ):
            continue
        match = compute_job_match(student, student_skills, job)
        if only_eligible and not match["eligibility"]["eligible"]:
            continue
        drv = drive_by_job.get(job.id)
        results.append({
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "required_skills": job.required_skills,
            "package_lpa": job.package_lpa,
            "location": job.location,
            "job_type": job.job_type,
            "min_cgpa": job.min_cgpa,
            "max_backlogs": job.max_backlogs,
            "allowed_branches": job.allowed_branches,
            "deadline": job.deadline.isoformat(),
            "company": {
                "id": comp.id,
                "name": comp.name,
                "industry": comp.industry,
                "website": comp.website,
            },
            "drive": {
                "id": drv.id,
                "drive_date": drv.drive_date.isoformat(),
                "mode": drv.mode,
                "rounds": drv.rounds,
            } if drv else None,
            "applied_status": applied_map.get(job.id),
            **match,
        })

    results.sort(key=lambda x: (x["eligibility"]["eligible"], x["match_score"]), reverse=True)
    return results
