from collections import Counter
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.errors import AppError
from app.core.security import (
    ensure_password_not_reused,
    hash_password,
    record_password_history,
    validate_password_policy,
    verify_password,
)
from app.models.platform import AlumniStory, Notification
from app.models.recruitment import Company, Job
from app.models.student import Student
from app.models.timscdr import AlumniProfile, PlacementRecruiter, TrainingSession
from app.models.user import User
from app.routers.students import serialize_profile

router = APIRouter(prefix="/common", tags=["common"])


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=1, max_length=128)


@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": r.id,
                "title": r.title,
                "body": r.body,
                "type": r.type,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not n:
        raise AppError(404, "NOTIF_NOT_FOUND", "Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"message": "All notifications marked read"}


@router.get("/alumni")
def list_alumni_stories(
    branch: str = Query(default=""),
    company: str = Query(default=""),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AlumniStory)
    if branch.strip():
        q = q.filter(AlumniStory.branch == branch.strip().upper())
    if company.strip():
        q = q.filter(AlumniStory.company.ilike(f"%{company.strip()}%"))
    rows = q.order_by(AlumniStory.package_lpa.desc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "batch": r.batch,
            "branch": r.branch,
            "company": r.company,
            "package_lpa": r.package_lpa,
            "story": r.story,
            "interview_tips": r.interview_tips,
        }
        for r in rows
    ]


@router.get("/market-trends")
def get_market_trends(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = db.query(Job).filter(Job.status == "open").all()
    skill_counts: Counter = Counter()
    skill_pkg: dict = {}
    for j in jobs:
        for sk in (j.required_skills or []):
            skill_counts[sk] += 1
            skill_pkg.setdefault(sk, []).append(j.package_lpa)

    top_skills = [
        {
            "skill": sk,
            "demand_count": cnt,
            "avg_package_lpa": round(sum(skill_pkg[sk]) / len(skill_pkg[sk]), 1),
        }
        for sk, cnt in skill_counts.most_common(12)
    ]
    return {"total_open_jobs": len(jobs), "top_skills": top_skills}


@router.get("/search")
def global_search(
    q: str = Query(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    term = q.strip()
    if not term:
        return {
            "jobs": [],
            "companies": [],
            "alumni": [],
            "timscdr_alumni": [],
            "timscdr_recruiters": [],
            "timscdr_sessions": [],
        }
    pat = f"%{term}%"
    jobs = (
        db.query(Job, Company)
        .join(Company, Job.company_id == Company.id)
        .filter((Job.title.ilike(pat)) | (Company.name.ilike(pat)))
        .limit(10)
        .all()
    )
    companies = db.query(Company).filter(Company.name.ilike(pat)).limit(8).all()
    alumni = (
        db.query(AlumniStory)
        .filter((AlumniStory.name.ilike(pat)) | (AlumniStory.company.ilike(pat)))
        .limit(8)
        .all()
    )
    t_alumni = (
        db.query(AlumniProfile)
        .filter(
            AlumniProfile.verification_status == "verified",
            (AlumniProfile.full_name.ilike(pat))
            | (AlumniProfile.current_company.ilike(pat))
            | (AlumniProfile.current_designation.ilike(pat)),
        )
        .limit(8)
        .all()
    )
    t_recs = (
        db.query(PlacementRecruiter)
        .filter(
            PlacementRecruiter.verification_status == "verified",
            PlacementRecruiter.company_name.ilike(pat),
        )
        .limit(8)
        .all()
    )
    t_sessions = (
        db.query(TrainingSession)
        .filter(
            TrainingSession.verification_status == "verified",
            (TrainingSession.title.ilike(pat))
            | (TrainingSession.speaker_name.ilike(pat))
            | (TrainingSession.organization.ilike(pat)),
        )
        .limit(8)
        .all()
    )
    return {
        "jobs": [{"id": j.id, "title": j.title, "company": c.name, "package_lpa": j.package_lpa} for j, c in jobs],
        "companies": [{"id": c.id, "name": c.name, "industry": c.industry} for c in companies],
        "alumni": [{"id": a.id, "name": a.name, "company": a.company, "package_lpa": a.package_lpa} for a in alumni],
        "timscdr_alumni": [
            {
                "id": a.id,
                "full_name": a.full_name,
                "company": a.current_company,
                "designation": a.current_designation,
                "batch_label": a.batch_label,
                "image_url": a.image_url,
                "source_url": a.source_url,
            }
            for a in t_alumni
        ],
        "timscdr_recruiters": [
            {
                "id": r.id,
                "company_name": r.company_name,
                "confirmed_hires_count": r.confirmed_hires_count,
                "source_url": r.source_url,
            }
            for r in t_recs
        ],
        "timscdr_sessions": [
            {
                "id": s.id,
                "title": s.title,
                "speaker_name": s.speaker_name,
                "organization": s.organization,
                "academic_year": s.academic_year,
                "source_url": s.source_url,
            }
            for s in t_sessions
        ],
    }


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise AppError(400, "INVALID_PASSWORD", "Current password is incorrect")
    if payload.confirm_password is not None and payload.new_password != payload.confirm_password:
        raise AppError(400, "PASSWORD_MISMATCH", "Passwords do not match.")
    validate_password_policy(
        payload.new_password,
        role=current_user.role,
        name=current_user.name,
        email=current_user.email or "",
    )
    ensure_password_not_reused(db, current_user, payload.new_password)
    new_hash = hash_password(payload.new_password)
    record_password_history(db, current_user, new_hash)
    current_user.password_hash = new_hash
    current_user.password_changed_at = datetime.now(timezone.utc)
    current_user.token_version = (current_user.token_version or 1) + 1
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/export-data")
def export_my_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payload = {
        "user": {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role,
        }
    }
    if current_user.role == "STUDENT":
        st = db.query(Student).filter(Student.user_id == current_user.id).first()
        if st:
            payload["student_profile"] = serialize_profile(db, st).model_dump()
    return payload


@router.delete("/delete-account")
def delete_my_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "ADMIN":
        raise AppError(403, "FORBIDDEN", "Primary TPO Admin account cannot be self-deleted")
    db.delete(current_user)
    db.commit()
    return {"message": "Account permanently deleted"}
