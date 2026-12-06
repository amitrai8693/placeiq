from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.platform import Notification
from app.models.recruitment import Application, Company, Drive, Job
from app.models.student import Skill, Student, StudentSkill
from app.models.user import User
from app.routers.jobs import compute_job_match, evaluate_eligibility

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplyRequest(BaseModel):
    job_id: int


@router.get("/me")
def list_my_applications(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Application, Job, Company)
        .join(Job, Application.job_id == Job.id)
        .join(Company, Job.company_id == Company.id)
        .filter(Application.student_id == current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )
    job_ids = [job.id for _, job, _ in rows]
    drive_by_job = (
        {d.job_id: d for d in db.query(Drive).filter(Drive.job_id.in_(job_ids)).all()}
        if job_ids
        else {}
    )
    results = []
    for app, job, comp in rows:
        drv = drive_by_job.get(job.id)
        results.append(
            {
                "id": app.id,
                "job_id": job.id,
                "job_title": job.title,
                "company_name": comp.name,
                "package_lpa": job.package_lpa,
                "location": job.location,
                "status": app.status,
                "match_score": app.match_score,
                "remarks": app.remarks,
                "interview_date": app.interview_date.isoformat() if app.interview_date else None,
                "applied_at": app.applied_at.isoformat(),
                "updated_at": app.updated_at.isoformat(),
                "drive": {
                    "id": drv.id,
                    "drive_date": drv.drive_date.isoformat(),
                    "mode": drv.mode,
                }
                if drv
                else None,
            }
        )
    return results


@router.post("", status_code=201)
def apply_to_job(
    payload: ApplyRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")

    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise AppError(404, "JOB_NOT_FOUND", "Job not found")

    existing = (
        db.query(Application)
        .filter(Application.student_id == student.user_id, Application.job_id == job.id)
        .first()
    )
    if existing:
        raise AppError(409, "ALREADY_APPLIED", "You have already applied to this job")

    elig = evaluate_eligibility(student, job)
    if not elig["eligible"]:
        failed = [r["rule"] for r in elig["rules"] if not r["passed"]]
        raise AppError(
            403,
            "NOT_ELIGIBLE",
            f"You do not meet eligibility criteria: {', '.join(failed)}",
            {"failed_rules": failed},
        )

    skill_rows = (
        db.query(Skill.name)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == student.user_id)
        .all()
    )
    match = compute_job_match(student, [r[0] for r in skill_rows], job)

    app = Application(
        student_id=student.user_id,
        job_id=job.id,
        status="applied",
        match_score=match["match_score"],
    )
    db.add(app)
    comp = db.query(Company).filter(Company.id == job.company_id).first()
    db.add(
        Notification(
            user_id=current_user.id,
            title=f"Application Submitted: {job.title}",
            body=f"Applied to {comp.name if comp else 'Company'} with {match['match_score']}% AI match score.",
            type="application",
        )
    )
    db.commit()
    db.refresh(app)
    from app.routers.tpo import invalidate_analytics_cache

    invalidate_analytics_cache()
    drv = db.query(Drive).filter(Drive.job_id == job.id).first()
    return {
        "id": app.id,
        "job_id": app.job_id,
        "status": app.status,
        "match_score": app.match_score,
        "drive": {
            "id": drv.id,
            "drive_date": drv.drive_date.isoformat(),
            "mode": drv.mode,
        }
        if drv
        else None,
    }


@router.delete("/{application_id}", status_code=204)
def withdraw_application(
    application_id: int,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    app = (
        db.query(Application)
        .filter(Application.id == application_id, Application.student_id == current_user.id)
        .first()
    )
    if not app:
        raise AppError(404, "APPLICATION_NOT_FOUND", "Application not found")
    if app.status == "selected":
        raise AppError(400, "CANNOT_WITHDRAW_SELECTED", "Cannot withdraw an accepted/selected offer")
    db.delete(app)
    db.commit()
    from app.routers.tpo import invalidate_analytics_cache

    invalidate_analytics_cache()
