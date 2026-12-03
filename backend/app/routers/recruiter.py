from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import Notification
from app.models.recruitment import Application, Company, Job, Recruiter
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User
from app.routers.jobs import compute_job_match, evaluate_eligibility

router = APIRouter(prefix="/recruiter", tags=["recruiter"])


class CompanyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry: Optional[str] = Field(default=None, max_length=100)
    website: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None


class RecruiterJobIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    description: str = Field(..., min_length=5)
    required_skills: List[str] = ["Python", "SQL"]
    package_lpa: float = Field(..., ge=1.0, le=200.0)
    location: str = "Bengaluru"
    job_type: str = "Full-Time"
    min_cgpa: float = Field(default=6.5, ge=0.0, le=10.0)
    max_backlogs: int = Field(default=0, ge=0, le=20)
    allowed_branches: List[str] = ["CSE", "IT", "ECE"]
    deadline_days: int = Field(default=20, ge=1, le=90)
    status: str = "open"


class UpdateApplicationRequest(BaseModel):
    status: str
    remarks: str = ""
    interview_date: Optional[str] = None


def get_recruiter_company(db: Session, user_id: int) -> Company:
    rec = db.query(Recruiter).filter(Recruiter.user_id == user_id).first()
    if not rec:
        raise AppError(404, "RECRUITER_NOT_FOUND", "Recruiter profile not linked to any company")
    comp = db.query(Company).filter(Company.id == rec.company_id).first()
    if not comp:
        raise AppError(404, "COMPANY_NOT_FOUND", "Company not found")
    return comp


@router.get("/company")
def get_my_company(
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    jobs_cnt = db.query(Job).filter(Job.company_id == comp.id).count()
    apps_cnt = (
        db.query(Application)
        .join(Job, Application.job_id == Job.id)
        .filter(Job.company_id == comp.id)
        .count()
    )
    return {
        "id": comp.id,
        "name": comp.name,
        "industry": comp.industry,
        "website": comp.website,
        "description": comp.description,
        "logo_url": comp.logo_url,
        "jobs_count": jobs_cnt,
        "applications_count": apps_cnt,
    }


@router.put("/company")
def update_my_company(
    payload: CompanyUpdate,
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    for field in ("name", "industry", "website", "description"):
        val = getattr(payload, field)
        if val is not None:
            setattr(comp, field, val)
    db.commit()
    db.refresh(comp)
    return {
        "id": comp.id,
        "name": comp.name,
        "industry": comp.industry,
        "website": comp.website,
        "description": comp.description,
    }


@router.get("/jobs")
def list_my_jobs(
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    jobs = db.query(Job).filter(Job.company_id == comp.id).order_by(Job.id.desc()).all()
    results = []
    for j in jobs:
        app_cnt = db.query(Application).filter(Application.job_id == j.id).count()
        shortlisted_cnt = (
            db.query(Application)
            .filter(Application.job_id == j.id, Application.status.in_(["shortlisted", "interview", "selected"]))
            .count()
        )
        results.append({
            "id": j.id,
            "title": j.title,
            "description": j.description,
            "required_skills": j.required_skills,
            "package_lpa": j.package_lpa,
            "location": j.location,
            "job_type": j.job_type,
            "min_cgpa": j.min_cgpa,
            "max_backlogs": j.max_backlogs,
            "allowed_branches": j.allowed_branches,
            "deadline": j.deadline.isoformat(),
            "status": j.status,
            "applications_count": app_cnt,
            "shortlisted_count": shortlisted_cnt,
        })
    return results


@router.post("/jobs", status_code=201)
def create_recruiter_job(
    payload: RecruiterJobIn,
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    now = datetime.now(timezone.utc)
    job = Job(
        company_id=comp.id,
        title=payload.title,
        description=payload.description,
        required_skills=payload.required_skills,
        package_lpa=payload.package_lpa,
        location=payload.location,
        job_type=payload.job_type,
        min_cgpa=payload.min_cgpa,
        max_backlogs=payload.max_backlogs,
        allowed_branches=[b.upper() for b in payload.allowed_branches],
        deadline=now + timedelta(days=payload.deadline_days),
        status=payload.status,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"id": job.id, "title": job.title, "company": comp.name}


@router.put("/jobs/{job_id}")
def update_recruiter_job(
    job_id: int,
    payload: RecruiterJobIn,
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    job = db.query(Job).filter(Job.id == job_id, Job.company_id == comp.id).first()
    if not job:
        raise AppError(404, "JOB_NOT_FOUND", "Job not found for your company")
    job.title = payload.title
    job.description = payload.description
    job.required_skills = payload.required_skills
    job.package_lpa = payload.package_lpa
    job.location = payload.location
    job.job_type = payload.job_type
    job.min_cgpa = payload.min_cgpa
    job.max_backlogs = payload.max_backlogs
    job.allowed_branches = [b.upper() for b in payload.allowed_branches]
    job.status = payload.status
    db.commit()
    return {"id": job.id, "title": job.title}


@router.get("/candidates")
def list_ranked_candidates(
    job_id: Optional[int] = Query(default=None),
    branch: str = Query(default=""),
    min_cgpa: float = Query(default=0.0),
    skill: str = Query(default=""),
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    comp = get_recruiter_company(db, current_user.id)
    company_jobs = db.query(Job).filter(Job.company_id == comp.id).all()
    if not company_jobs:
        return []

    target_job = next((j for j in company_jobs if j.id == job_id), company_jobs[0])
    if job_id and target_job.id != job_id:
        raise AppError(403, "FORBIDDEN", "Job does not belong to your company")

    # Privacy-scoped: applicants for this job OR eligible students for this job
    apps = {
        a.student_id: a
        for a in db.query(Application).filter(Application.job_id == target_job.id).all()
    }
    students = db.query(Student, User).join(User, Student.user_id == User.id).all()

    all_skill_rows = (
        db.query(StudentSkill.student_id, Skill.name)
        .join(Skill, StudentSkill.skill_id == Skill.id)
        .all()
    )
    skills_by_st = {}
    for sid, sname in all_skill_rows:
        skills_by_st.setdefault(sid, []).append(sname)

    candidates = []
    skill_filter = skill.strip().lower()
    for st, usr in students:
        app = apps.get(st.user_id)
        elig = evaluate_eligibility(st, target_job)
        # Enforce privacy scope: must have applied OR be eligible
        if not app and not elig["eligible"]:
            continue
        if branch.strip() and st.branch.upper() != branch.strip().upper():
            continue
        if min_cgpa > 0 and st.cgpa < min_cgpa:
            continue

        st_skills = skills_by_st.get(st.user_id, [])
        if skill_filter and not any(skill_filter in s.lower() for s in st_skills):
            continue

        match = compute_job_match(st, st_skills, target_job)
        candidates.append({
            "student_id": st.user_id,
            "name": usr.name,
            "email": usr.email,
            "roll_no": st.roll_no,
            "branch": st.branch,
            "cgpa": st.cgpa,
            "backlogs": st.backlogs,
            "skills": st_skills,
            "match_score": app.match_score if app else match["match_score"],
            "eligible": elig["eligible"],
            "applied": bool(app),
            "application_id": app.id if app else None,
            "status": app.status if app else "eligible_not_applied",
            "remarks": app.remarks if app else "",
            "interview_date": app.interview_date.isoformat() if (app and app.interview_date) else None,
        })

    candidates.sort(key=lambda c: (c["applied"], c["match_score"]), reverse=True)
    return {"job": {"id": target_job.id, "title": target_job.title}, "candidates": candidates}


@router.patch("/applications/{application_id}")
def update_candidate_application(
    application_id: int,
    payload: UpdateApplicationRequest,
    current_user: User = Depends(require_roles("recruiter")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("applied", "shortlisted", "interview", "selected", "rejected"):
        raise AppError(400, "INVALID_STATUS", "Invalid application status")

    comp = get_recruiter_company(db, current_user.id)
    app = (
        db.query(Application)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.id == application_id, Job.company_id == comp.id)
        .first()
    )
    if not app:
        raise AppError(404, "APPLICATION_NOT_FOUND", "Application not found for your company")

    app.status = payload.status
    app.remarks = payload.remarks
    if payload.interview_date:
        try:
            app.interview_date = datetime.fromisoformat(payload.interview_date.replace("Z", "+00:00"))
        except Exception:
            pass

    job = db.query(Job).filter(Job.id == app.job_id).first()
    db.add(
        Notification(
            user_id=app.student_id,
            title=f"{comp.name}: {job.title if job else 'Role'} Update",
            body=f"Status updated to {payload.status.upper()}."
            + (f" Remarks: {payload.remarks}" if payload.remarks else ""),
            type="application",
        )
    )
    db.commit()
    return {"id": app.id, "status": app.status}
