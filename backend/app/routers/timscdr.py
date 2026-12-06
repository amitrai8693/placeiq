import os
import re
import uuid
from typing import List, Optional
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.models.timscdr import (
    AlumniAchievement,
    AlumniActivity,
    AlumniProfile,
    AlumniTestimonial,
    AlumniVideo,
    DataSource,
    OfficialDocument,
    PlacementRecord,
    PlacementRecruiter,
    PlacementStatistic,
    SyncHistory,
    TrainingSession,
)
from app.models.user import User
from app.services.timscdr_sync_service import (
    count_pending_items,
    ensure_timscdr_seeded,
    list_pending_review_items,
    load_verified_snapshot,
    manual_import_timscdr_record,
    review_timscdr_item,
    run_live_sync,
)

router = APIRouter(prefix="/timscdr", tags=["timscdr"])


def _paginate(query, page: int, page_size: int):
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return total, items


def _meta(row) -> dict:
    return {
        "source_url": row.source_url,
        "source_title": row.source_title,
        "collected_at": row.collected_at.isoformat() if row.collected_at else None,
        "academic_year": row.academic_year or "Not Publicly Available",
        "verification_status": row.verification_status,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


class SyncTriggerRequest(BaseModel):
    auto_approve: bool = False


class ReviewActionRequest(BaseModel):
    target_type: str
    item_id: int
    action: str = Field(..., pattern="^(approve|reject)$")


class ManualImportRequest(BaseModel):
    target_type: str
    auto_approve: bool = False
    payload: dict


@router.get("/overview")
def get_timscdr_overview(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    stats = (
        db.query(PlacementStatistic)
        .filter(PlacementStatistic.verification_status == "verified")
        .all()
    )
    latest_sync = (
        db.query(DataSource.last_synced_at)
        .filter(DataSource.last_synced_at.isnot(None))
        .order_by(DataSource.last_synced_at.desc())
        .first()
    )
    return {
        "total_cohorts": len(stats),
        "total_cohort_rows": sum(s.total_students for s in stats),
        "confirmed_placements": sum(s.confirmed_total_count for s in stats),
        "final_placements": sum(s.placed_count for s in stats),
        "internship_only": sum(s.internship_only_count for s in stats),
        "confirmed_recruiters": db.query(PlacementRecruiter)
        .filter(
            PlacementRecruiter.verification_status == "verified",
            PlacementRecruiter.has_confirmed_hires.is_(True),
        )
        .count(),
        "distinguished_alumni_count": db.query(AlumniProfile)
        .filter(AlumniProfile.verification_status == "verified")
        .count(),
        "achievements_count": db.query(AlumniAchievement)
        .filter(AlumniAchievement.verification_status == "verified")
        .count(),
        "testimonials_count": db.query(AlumniTestimonial)
        .filter(AlumniTestimonial.verification_status == "verified")
        .count(),
        "activities_count": db.query(AlumniActivity)
        .filter(AlumniActivity.verification_status == "verified")
        .count(),
        "training_sessions_count": db.query(TrainingSession)
        .filter(TrainingSession.verification_status == "verified")
        .count(),
        "documents_count": db.query(OfficialDocument)
        .filter(OfficialDocument.verification_status == "verified")
        .count(),
        "highest_package_display": "Not Publicly Available",
        "average_package_display": "Not Publicly Available",
        "salary_disclosure_note": (
            "TIMSCDR official public placement PDFs and webpages disclose employer names and placement types "
            "but do not publish individual or aggregate LPA salary packages."
        ),
        "recruiter_logo_policy": (
            "Confirmed recruiters listed here are derived strictly from student-by-student official TIMSCDR placement PDFs. "
            "Website showcase logos alone are never treated as confirmed hiring records."
        ),
        "last_synced_at": latest_sync[0].isoformat() if latest_sync and latest_sync[0] else None,
    }


@router.get("/about-placement")
def get_about_placement(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    snap = load_verified_snapshot()
    data = snap.get("about_placement")
    if not data:
        raise AppError(404, "ABOUT_PLACEMENT_NOT_FOUND", "About Placement data not found")
    return data


@router.get("/placement-stats")
def get_placement_stats(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    rows = (
        db.query(PlacementStatistic)
        .filter(PlacementStatistic.verification_status == "verified")
        .order_by(PlacementStatistic.passing_year.desc(), PlacementStatistic.batch_label.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "batch_label": r.batch_label,
                "passing_year": r.passing_year,
                "program": r.program,
                "total_students": r.total_students,
                "placed_count": r.placed_count,
                "internship_only_count": r.internship_only_count,
                "confirmed_total_count": r.confirmed_total_count,
                "on_campus_count": r.on_campus_count,
                "off_campus_count": r.off_campus_count,
                "unique_recruiters_count": r.unique_recruiters_count,
                "confirmation_rate_pct": round((r.confirmed_total_count / r.total_students) * 100, 1)
                if r.total_students
                else 0.0,
                "highest_package_lpa": r.highest_package_lpa,
                "average_package_lpa": r.average_package_lpa,
                "highest_package_display": f"{r.highest_package_lpa} LPA" if r.highest_package_lpa else "Not Publicly Available",
                "average_package_display": f"{r.average_package_lpa} LPA" if r.average_package_lpa else "Not Publicly Available",
                "official_report_url": r.official_report_url,
                **_meta(r),
            }
            for r in rows
        ]
    }


@router.get("/placement-records")
def list_placement_records(
    q: str = "",
    batch_label: str = "",
    employer_name: str = "",
    category: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    query = db.query(PlacementRecord).filter(PlacementRecord.verification_status == "verified")
    if q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            PlacementRecord.student_name.ilike(pat) | PlacementRecord.employer_name.ilike(pat)
        )
    if batch_label.strip():
        query = query.filter(PlacementRecord.batch_label == batch_label.strip())
    if employer_name.strip():
        query = query.filter(PlacementRecord.employer_name.ilike(f"%{employer_name.strip()}%"))
    if category.strip():
        query = query.filter(PlacementRecord.category == category.strip())

    query = query.order_by(PlacementRecord.passing_year.desc(), PlacementRecord.id.asc())
    total, rows = _paginate(query, page, page_size)

    batches = [
        r[0]
        for r in db.query(PlacementStatistic.batch_label)
        .filter(PlacementStatistic.verification_status == "verified")
        .order_by(PlacementStatistic.passing_year.desc())
        .all()
    ]
    top_employers = [
        {"employer_name": emp, "count": cnt}
        for emp, cnt in db.query(PlacementRecord.employer_name, func.count(PlacementRecord.id))
        .filter(PlacementRecord.verification_status == "verified")
        .group_by(PlacementRecord.employer_name)
        .order_by(func.count(PlacementRecord.id).desc())
        .limit(15)
        .all()
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "facets": {
            "batches": batches,
            "categories": ["Final Placement", "Internship Only"],
            "top_employers": top_employers,
        },
        "items": [
            {
                "id": r.id,
                "batch_label": r.batch_label,
                "passing_year": r.passing_year,
                "student_name": r.student_name,
                "discipline": r.discipline,
                "placement_type": r.placement_type,
                "category": r.category,
                "employer_name": r.employer_name,
                "role_title": r.role_title or "Not Publicly Available",
                "package_display": f"{r.package_lpa} LPA" if r.package_lpa else "Not Publicly Available",
                **_meta(r),
            }
            for r in rows
        ],
    }


@router.get("/recruiters")
def list_recruiters(
    q: str = "",
    batch_label: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    query = db.query(PlacementRecruiter).filter(PlacementRecruiter.verification_status == "verified")
    if q.strip():
        query = query.filter(PlacementRecruiter.company_name.ilike(f"%{q.strip()}%"))
    query = query.order_by(PlacementRecruiter.confirmed_hires_count.desc(), PlacementRecruiter.company_name.asc())

    # If filtering by batch_label inside JSON list, filter cleanly in Python to stay DB-agnostic (SQLite + Postgres)
    if batch_label.strip():
        all_rows = query.all()
        filtered = [r for r in all_rows if batch_label.strip() in (r.confirmed_batches or [])]
        total = len(filtered)
        rows = filtered[(page - 1) * page_size : page * page_size]
    else:
        total, rows = _paginate(query, page, page_size)

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": r.id,
                "company_name": r.company_name,
                "industry": r.industry or "Not Publicly Available",
                "logo_url": r.logo_url,
                "has_confirmed_hires": r.has_confirmed_hires,
                "confirmed_hires_count": r.confirmed_hires_count,
                "confirmed_batches": r.confirmed_batches or [],
                "notes": r.notes,
                **_meta(r),
            }
            for r in rows
        ],
    }


@router.get("/alumni")
def list_alumni_directory(
    q: str = "",
    passing_year: Optional[int] = None,
    company: str = "",
    designation: str = "",
    industry: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=60),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    query = db.query(AlumniProfile).filter(AlumniProfile.verification_status == "verified")
    if q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            AlumniProfile.full_name.ilike(pat)
            | AlumniProfile.current_company.ilike(pat)
            | AlumniProfile.current_designation.ilike(pat)
        )
    if passing_year is not None:
        query = query.filter(AlumniProfile.passing_year == passing_year)
    if company.strip():
        query = query.filter(AlumniProfile.current_company.ilike(f"%{company.strip()}%"))
    if designation.strip():
        query = query.filter(AlumniProfile.current_designation.ilike(f"%{designation.strip()}%"))
    if industry.strip():
        query = query.filter(AlumniProfile.industry == industry.strip())

    query = query.order_by(AlumniProfile.passing_year.desc().nullslast(), AlumniProfile.full_name.asc())
    total, rows = _paginate(query, page, page_size)

    all_verified = db.query(AlumniProfile).filter(AlumniProfile.verification_status == "verified").all()
    years = sorted({r.passing_year for r in all_verified if r.passing_year is not None}, reverse=True)
    companies = sorted({r.current_company for r in all_verified if r.current_company != "Not Publicly Available"})
    designations = sorted({r.current_designation for r in all_verified if r.current_designation != "Not Publicly Available"})
    industries = sorted({r.industry for r in all_verified if r.industry != "Not Publicly Available"})

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "facets": {
            "passing_years": years,
            "companies": companies,
            "designations": designations,
            "industries": industries,
        },
        "items": [
            {
                "id": r.id,
                "full_name": r.full_name,
                "passing_year": r.passing_year,
                "batch_label": r.batch_label,
                "current_company": r.current_company,
                "current_designation": r.current_designation,
                "industry": r.industry,
                "category": r.category,
                "public_profile_url": r.public_profile_url,
                "image_url": r.image_url,
                "bio": r.bio,
                "achievements": [
                    {
                        "id": a.id,
                        "achievement_title": a.achievement_title,
                        "organization": a.organization,
                        "year_awarded": a.year_awarded,
                        "description": a.description,
                        "source_url": a.source_url,
                    }
                    for a in r.achievements
                    if a.verification_status == "verified"
                ],
                **_meta(r),
            }
            for r in rows
        ],
    }


@router.get("/alumni/{profile_id}")
def get_alumni_profile_detail(
    profile_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    r = (
        db.query(AlumniProfile)
        .filter(AlumniProfile.id == profile_id, AlumniProfile.verification_status == "verified")
        .first()
    )
    if not r:
        raise AppError(404, "ALUMNI_NOT_FOUND", "Alumni profile not found")

    parts = r.full_name.split() if r.full_name else []
    testimonials = []
    mentoring_sessions = []
    if parts:
        short_name = f"{parts[0]} {parts[-1]}" if len(parts) >= 2 else parts[0]
        cand = (
            db.query(AlumniTestimonial)
            .filter(
                AlumniTestimonial.verification_status == "verified",
                AlumniTestimonial.alumni_name.ilike(f"%{r.full_name}%")
                | AlumniTestimonial.alumni_name.ilike(f"%{short_name}%"),
            )
            .all()
        )
        testimonials = [
            {
                "id": t.id,
                "alumni_name": t.alumni_name,
                "batch_label": t.batch_label,
                "role_company": t.role_company,
                "testimonial_text": t.testimonial_text,
                "image_url": t.image_url,
                "source_url": t.source_url,
            }
            for t in cand
        ]

        trn_matches = (
            db.query(TrainingSession)
            .filter(
                TrainingSession.verification_status == "verified",
                TrainingSession.speaker_name.ilike(f"%{r.full_name}%")
                | TrainingSession.speaker_name.ilike(f"%{short_name}%"),
            )
            .all()
        )
        for trn in trn_matches:
            mentoring_sessions.append(
                {
                    "id": f"trn-{trn.id}",
                    "title": trn.title,
                    "category": trn.category,
                    "organization": trn.organization,
                    "session_date": trn.session_date,
                    "academic_year": trn.academic_year,
                    "source_url": trn.source_url,
                }
            )

        act_matches = (
            db.query(AlumniActivity)
            .filter(
                AlumniActivity.verification_status == "verified",
                AlumniActivity.title.ilike(f"%{r.full_name}%")
                | AlumniActivity.speaker_name.ilike(f"%{r.full_name}%")
                | AlumniActivity.description.ilike(f"%{r.full_name}%"),
            )
            .all()
        )
        for act in act_matches:
            mentoring_sessions.append(
                {
                    "id": f"act-{act.id}",
                    "title": act.title,
                    "category": act.activity_type,
                    "organization": act.speaker_company,
                    "session_date": act.event_date,
                    "academic_year": act.academic_year,
                    "source_url": act.source_url,
                }
            )

    return {
        "id": r.id,
        "full_name": r.full_name,
        "passing_year": r.passing_year,
        "batch_label": r.batch_label,
        "current_company": r.current_company,
        "current_designation": r.current_designation,
        "industry": r.industry,
        "category": r.category,
        "public_profile_url": r.public_profile_url,
        "image_url": r.image_url,
        "bio": r.bio,
        "achievements": [
            {
                "id": a.id,
                "achievement_title": a.achievement_title,
                "organization": a.organization,
                "year_awarded": a.year_awarded,
                "description": a.description,
                "source_url": a.source_url,
            }
            for a in r.achievements
            if a.verification_status == "verified"
        ],
        "mentoring_sessions": mentoring_sessions,
        "testimonials": testimonials,
        **_meta(r),
    }


@router.get("/stories")
def list_alumni_stories_and_testimonials(
    q: str = "",
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    ach_q = db.query(AlumniAchievement).filter(AlumniAchievement.verification_status == "verified")
    tst_q = db.query(AlumniTestimonial).filter(AlumniTestimonial.verification_status == "verified")
    if q.strip():
        pat = f"%{q.strip()}%"
        ach_q = ach_q.filter(
            AlumniAchievement.alumni_name.ilike(pat)
            | AlumniAchievement.achievement_title.ilike(pat)
            | AlumniAchievement.organization.ilike(pat)
        )
        tst_q = tst_q.filter(
            AlumniTestimonial.alumni_name.ilike(pat)
            | AlumniTestimonial.role_company.ilike(pat)
            | AlumniTestimonial.testimonial_text.ilike(pat)
        )

    achievements = ach_q.order_by(AlumniAchievement.id.asc()).all()
    testimonials = tst_q.order_by(AlumniTestimonial.id.asc()).all()

    return {
        "achievements": [
            {
                "id": a.id,
                "alumni_name": a.alumni_name,
                "batch_label": a.batch_label or "Not Publicly Available",
                "achievement_title": a.achievement_title,
                "organization": a.organization or "Not Publicly Available",
                "year_awarded": a.year_awarded or "Not Publicly Available",
                "description": a.description,
                "image_url": a.profile.image_url if a.profile else "",
                **_meta(a),
            }
            for a in achievements
        ],
        "testimonials": [
            {
                "id": t.id,
                "alumni_name": t.alumni_name,
                "batch_label": t.batch_label or "Not Publicly Available",
                "role_company": t.role_company or "Not Publicly Available",
                "testimonial_text": t.testimonial_text,
                "image_url": t.image_url,
                **_meta(t),
            }
            for t in testimonials
        ],
    }


@router.get("/activities")
def list_activities_and_training(
    kind: str = "all",  # all | activities | training | mock_interviews | guest_lectures
    q: str = "",
    academic_year: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(18, ge=1, le=80),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    unified: list[dict] = []

    if kind in {"all", "activities"}:
        act_q = db.query(AlumniActivity).filter(AlumniActivity.verification_status == "verified")
        if academic_year.strip():
            act_q = act_q.filter(AlumniActivity.academic_year == academic_year.strip())
        if q.strip():
            pat = f"%{q.strip()}%"
            act_q = act_q.filter(
                AlumniActivity.title.ilike(pat)
                | AlumniActivity.speaker_name.ilike(pat)
                | AlumniActivity.speaker_company.ilike(pat)
                | AlumniActivity.description.ilike(pat)
            )
        for a in act_q.all():
            unified.append({
                "record_kind": "activity",
                "id": f"act-{a.id}",
                "title": a.title,
                "category": a.activity_type,
                "speaker_name": a.speaker_name or "Not Publicly Available",
                "organization": a.speaker_company or "Not Publicly Available",
                "event_date": a.event_date or "Not Publicly Available",
                "description": a.description,
                **_meta(a),
            })

    if kind in {"all", "training", "mock_interviews", "guest_lectures"}:
        trn_q = db.query(TrainingSession).filter(TrainingSession.verification_status == "verified")
        if kind == "mock_interviews":
            trn_q = trn_q.filter(TrainingSession.category == "Mock Interview")
        elif kind == "guest_lectures":
            trn_q = trn_q.filter(TrainingSession.category == "Guest Lecture")
        elif kind == "training":
            trn_q = trn_q.filter(TrainingSession.category != "Guest Lecture")
        if academic_year.strip():
            trn_q = trn_q.filter(TrainingSession.academic_year == academic_year.strip())
        if q.strip():
            pat = f"%{q.strip()}%"
            trn_q = trn_q.filter(
                TrainingSession.title.ilike(pat)
                | TrainingSession.speaker_name.ilike(pat)
                | TrainingSession.organization.ilike(pat)
            )
        for t in trn_q.all():
            unified.append({
                "record_kind": "training",
                "id": f"trn-{t.id}",
                "title": t.title,
                "category": t.category,
                "speaker_name": t.speaker_name or "Not Publicly Available",
                "organization": t.organization or "Not Publicly Available",
                "event_date": t.session_date or "Not Publicly Available",
                "description": t.description,
                **_meta(t),
            })

    unified.sort(key=lambda x: (x["academic_year"], x["event_date"], x["title"]), reverse=True)
    all_ays = sorted(
        {
            *(r[0] for r in db.query(AlumniActivity.academic_year).filter(AlumniActivity.verification_status == "verified").all() if r[0]),
            *(r[0] for r in db.query(TrainingSession.academic_year).filter(TrainingSession.verification_status == "verified").all() if r[0]),
        },
        reverse=True,
    )

    total = len(unified)
    items = unified[(page - 1) * page_size : page * page_size]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "academic_years": all_ays,
        "items": items,
    }


@router.get("/documents")
def list_official_documents(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    docs = (
        db.query(OfficialDocument)
        .filter(OfficialDocument.verification_status == "verified")
        .order_by(OfficialDocument.batch_label.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": d.id,
                "title": d.title,
                "document_type": d.document_type,
                "batch_label": d.batch_label,
                "file_url": d.file_url,
                "summary": d.summary,
                "page_count": d.page_count,
                **_meta(d),
            }
            for d in docs
        ]
    }


@router.get("/sources")
def list_sources_and_sync_status(
    _user: User = Depends(require_roles("TPO", "ADMIN")),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    sources = db.query(DataSource).order_by(DataSource.id.asc()).all()
    history = db.query(SyncHistory).order_by(SyncHistory.started_at.desc()).limit(20).all()
    return {
        "pending_review_count": count_pending_items(db),
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "url": s.url,
                "source_type": s.source_type,
                "access_status": s.access_status,
                "robots_policy": s.robots_policy,
                "terms_note": s.terms_note,
                "sync_enabled": s.sync_enabled,
                "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
                "last_status": s.last_status,
                "last_error": s.last_error,
                "record_count": s.record_count,
            }
            for s in sources
        ],
        "sync_history": [
            {
                "id": h.id,
                "started_at": h.started_at.isoformat() if h.started_at else None,
                "completed_at": h.completed_at.isoformat() if h.completed_at else None,
                "mode": h.mode,
                "status": h.status,
                "sources_checked": h.sources_checked,
                "inserted_count": h.inserted_count,
                "updated_count": h.updated_count,
                "unchanged_count": h.unchanged_count,
                "skipped_count": h.skipped_count,
                "pending_review_count": h.pending_review_count,
                "errors": h.errors or [],
                "summary": h.summary,
            }
            for h in history
        ],
    }


@router.post("/sync")
def trigger_manual_sync(
    body: SyncTriggerRequest,
    current_user: User = Depends(require_roles("TPO", "ADMIN")),
    db: Session = Depends(get_db),
):
    history = run_live_sync(
        db,
        triggered_by=current_user.id,
        auto_approve=body.auto_approve,
        mode="manual_sync",
    )
    return {
        "id": history.id,
        "status": history.status,
        "sources_checked": history.sources_checked,
        "inserted_count": history.inserted_count,
        "unchanged_count": history.unchanged_count,
        "skipped_count": history.skipped_count,
        "pending_review_count": history.pending_review_count,
        "errors": history.errors or [],
        "summary": history.summary,
    }


@router.get("/pending")
def list_pending_items(
    status: str = Query("pending_review", pattern="^(pending_review|rejected)$"),
    _user: User = Depends(require_roles("TPO", "ADMIN")),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    items = list_pending_review_items(db, status_filter=status)
    return {
        "total": len(items),
        "items": [
            {
                **it,
                "collected_at": it["collected_at"].isoformat() if it.get("collected_at") else None,
            }
            for it in items
        ],
    }


@router.post("/review")
def review_pending_item(
    body: ReviewActionRequest,
    _user: User = Depends(require_roles("TPO", "ADMIN")),
    db: Session = Depends(get_db),
):
    try:
        updated = review_timscdr_item(db, body.target_type, body.item_id, body.action)
    except ValueError as exc:
        raise AppError(400, "INVALID_REVIEW_REQUEST", str(exc)) from exc
    except LookupError as exc:
        raise AppError(404, "RECORD_NOT_FOUND", str(exc)) from exc
    return {
        "message": f"Record {body.action}d successfully",
        "item": {
            **updated,
            "collected_at": updated["collected_at"].isoformat() if updated.get("collected_at") else None,
        },
    }


@router.post("/manual-import")
def manual_import_record(
    body: ManualImportRequest,
    _user: User = Depends(require_roles("TPO", "ADMIN")),
    db: Session = Depends(get_db),
):
    try:
        created = manual_import_timscdr_record(
            db,
            target_type=body.target_type,
            payload=body.payload,
            auto_approve=body.auto_approve,
        )
    except ValueError as exc:
        raise AppError(400, "MANUAL_IMPORT_ERROR", str(exc)) from exc
    return {
        "message": "Record imported successfully",
        "item": {
            **created,
            "collected_at": created["collected_at"].isoformat() if created.get("collected_at") else None,
        },
    }


DEFAULT_CAMPUS_BG_URL = ""
ALLOWED_VIDEO_EXTS = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".m4v": "video/mp4",
    ".ogg": "video/ogg",
    ".ogv": "video/ogg",
}
EMBED_BLOCKED_DOMAINS = ("youtube.com", "youtu.be", "youtube-nocookie.com", "vimeo.com")
MAX_ALUMNI_VIDEO_BYTES = 50 * 1024 * 1024  # 50 MB


class AlumniVideoCreateRequest(BaseModel):
    alumni_name: str = Field(..., min_length=2, max_length=160)
    batch_label: str = Field(default="MCA Alumni", min_length=2, max_length=64)
    current_company: str = Field(default="", max_length=200)
    current_designation: str = Field(default="", max_length=200)
    video_url: str = Field(..., min_length=5, max_length=600)
    poster_url: str = Field(default="", max_length=600)
    background_image_url: str = Field(default="", max_length=600)
    display_order: int = Field(default=1, ge=1, le=999)
    is_featured: bool = False
    is_active: bool = True
    source_url: str = Field(default="https://www.timscdrmumbai.in/", max_length=500)
    source_title: str = Field(default="Direct Alumni Video", max_length=255)


class AlumniVideoUpdateRequest(BaseModel):
    alumni_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    batch_label: Optional[str] = Field(default=None, min_length=2, max_length=64)
    current_company: Optional[str] = Field(default=None, max_length=200)
    current_designation: Optional[str] = Field(default=None, max_length=200)
    video_url: Optional[str] = Field(default=None, min_length=5, max_length=600)
    poster_url: Optional[str] = Field(default=None, max_length=600)
    background_image_url: Optional[str] = Field(default=None, max_length=600)
    display_order: Optional[int] = Field(default=None, ge=1, le=999)
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = None
    source_url: Optional[str] = Field(default=None, max_length=500)
    source_title: Optional[str] = Field(default=None, max_length=255)


class AlumniVideoReorderRequest(BaseModel):
    ordered_ids: List[int] = Field(..., min_length=1)


def _classify_and_validate_video_url(raw_url: str) -> tuple[str, str, str]:
    clean = (raw_url or "").strip()
    if not clean:
        raise AppError(400, "INVALID_VIDEO_URL", "Video URL cannot be empty.")
    low = clean.lower()
    if low.startswith("/api/v1/timscdr/alumni-videos/media/"):
        return "uploaded", clean, ""

    if not (low.startswith("https://") or low.startswith("http://")):
        raise AppError(
            400,
            "INVALID_VIDEO_URL",
            "Video URL must start with https://, http://, or be an uploaded media file.",
        )

    parsed = urlparse(clean)
    host = (parsed.hostname or "").lower()
    if any(dom in host for dom in EMBED_BLOCKED_DOMAINS):
        raise AppError(
            400,
            "UNSUPPORTED_EMBED_SOURCE",
            "YouTube and Vimeo links are not allowed. Upload an MP4/WebM/MOV/M4V video file or enter a direct video file URL.",
        )

    ext = os.path.splitext(parsed.path.lower())[1]
    if ext not in ALLOWED_VIDEO_EXTS:
        raise AppError(
            400,
            "INVALID_VIDEO_URL",
            "Please enter a direct video file URL ending in .mp4, .webm, .mov, .m4v, or .ogg (or upload a video file).",
        )

    return "mp4", clean, ""


def _serialize_alumni_video(row: AlumniVideo) -> dict:
    return {
        "id": row.id,
        "alumni_name": row.alumni_name,
        "batch_label": row.batch_label,
        "current_company": row.current_company,
        "current_designation": row.current_designation,
        "video_type": row.video_type,
        "video_url": row.video_url,
        "poster_url": row.poster_url,
        "background_image_url": row.background_image_url or "",
        "display_order": row.display_order,
        "is_featured": bool(row.is_featured),
        "is_active": bool(row.is_active),
        "source_url": row.source_url,
        "source_title": row.source_title,
        "verification_status": row.verification_status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/alumni-videos")
def list_public_alumni_videos(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    rows = (
        db.query(AlumniVideo)
        .filter(AlumniVideo.is_active.is_(True), AlumniVideo.video_type.in_(["mp4", "uploaded"]))
        .order_by(AlumniVideo.is_featured.desc(), AlumniVideo.display_order.asc(), AlumniVideo.id.asc())
        .all()
    )
    return {
        "items": [_serialize_alumni_video(r) for r in rows],
    }


@router.get("/alumni-videos/media/{filename}")
def stream_uploaded_alumni_video(filename: str, request: Request):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", filename or ""):
        raise AppError(400, "INVALID_FILENAME", "Invalid video filename")
    settings = get_settings()
    video_dir = os.path.join(settings.UPLOAD_DIR, "alumni_videos")
    target = os.path.abspath(os.path.join(video_dir, filename))
    if not target.startswith(os.path.abspath(video_dir) + os.sep) or not os.path.isfile(target):
        raise AppError(404, "VIDEO_NOT_FOUND", "Uploaded alumni video not found")
    ext = os.path.splitext(filename)[1].lower()
    media_type = ALLOWED_VIDEO_EXTS.get(ext, "video/mp4")

    file_size = os.path.getsize(target)
    range_header = request.headers.get("range")
    if range_header:
        m = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
        if m:
            start_str, end_str = m.groups()
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else max(0, file_size - 1)
            end = min(end, file_size - 1)
            if start > end or start >= file_size:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
                )
            length = end - start + 1

            def _iter_range(chunk_size: int = 65536):
                remaining = length
                with open(target, "rb") as fh:
                    fh.seek(start)
                    while remaining > 0:
                        chunk = fh.read(min(chunk_size, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        yield chunk

            return StreamingResponse(
                _iter_range(),
                status_code=206,
                media_type=media_type,
                headers={
                    "Content-Range": f"bytes {start}-{end}/{file_size}",
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(length),
                },
            )

    return FileResponse(target, media_type=media_type, filename=filename, headers={"Accept-Ranges": "bytes"})


@router.get("/admin/alumni-videos")
def list_admin_alumni_videos(
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    rows = (
        db.query(AlumniVideo)
        .filter(AlumniVideo.video_type.in_(["mp4", "uploaded"]))
        .order_by(AlumniVideo.is_featured.desc(), AlumniVideo.display_order.asc(), AlumniVideo.id.asc())
        .all()
    )
    return {"items": [_serialize_alumni_video(r) for r in rows]}


@router.post("/admin/alumni-videos", status_code=201)
def create_alumni_video(
    body: AlumniVideoCreateRequest,
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    vtype, canonical_url, auto_poster = _classify_and_validate_video_url(body.video_url)
    row = AlumniVideo(
        alumni_name=body.alumni_name.strip(),
        batch_label=body.batch_label.strip(),
        current_company=body.current_company.strip(),
        current_designation=body.current_designation.strip(),
        video_type=vtype,
        video_url=canonical_url,
        poster_url=(body.poster_url or "").strip() or auto_poster,
        background_image_url=(body.background_image_url or "").strip() or DEFAULT_CAMPUS_BG_URL,
        display_order=body.display_order,
        is_featured=body.is_featured,
        is_active=body.is_active,
        source_url=(body.source_url or "").strip() or canonical_url,
        source_title=(body.source_title or "").strip() or "Admin Added Video",
        verification_status="verified",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_alumni_video(row)


@router.post("/admin/alumni-videos/upload", status_code=201)
async def upload_alumni_video(
    file: UploadFile = File(...),
    alumni_name: str = Form(...),
    batch_label: str = Form("MCA Alumni"),
    current_company: str = Form(""),
    current_designation: str = Form(""),
    background_image_url: str = Form(DEFAULT_CAMPUS_BG_URL),
    display_order: int = Form(1),
    is_featured: bool = Form(False),
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    ensure_timscdr_seeded(db)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise AppError(400, "UNSUPPORTED_VIDEO_FORMAT", "Only MP4, WebM, MOV, or M4V video files are supported.")
    data = await file.read()
    if not data:
        raise AppError(400, "EMPTY_VIDEO_FILE", "Uploaded video file is empty.")
    if len(data) > MAX_ALUMNI_VIDEO_BYTES:
        raise AppError(413, "VIDEO_TOO_LARGE", "Video file exceeds 50 MB size limit.")

    settings = get_settings()
    video_dir = os.path.join(settings.UPLOAD_DIR, "alumni_videos")
    os.makedirs(video_dir, exist_ok=True)
    safe_name = f"alumni_{uuid.uuid4().hex[:16]}{ext}"
    with open(os.path.join(video_dir, safe_name), "wb") as f:
        f.write(data)

    row = AlumniVideo(
        alumni_name=alumni_name.strip(),
        batch_label=(batch_label or "MCA Alumni").strip(),
        current_company=(current_company or "").strip(),
        current_designation=(current_designation or "").strip(),
        video_type="uploaded",
        video_url=f"/api/v1/timscdr/alumni-videos/media/{safe_name}",
        poster_url="",
        background_image_url=(background_image_url or "").strip() or DEFAULT_CAMPUS_BG_URL,
        display_order=max(1, int(display_order)),
        is_featured=bool(is_featured),
        is_active=True,
        source_url="https://www.timscdrmumbai.in/",
        source_title="Admin Uploaded Alumni Video",
        verification_status="verified",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_alumni_video(row)


@router.patch("/admin/alumni-videos/reorder")
def reorder_alumni_videos(
    body: AlumniVideoReorderRequest,
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    rows = {r.id: r for r in db.query(AlumniVideo).all()}
    order_idx = 1
    for vid in body.ordered_ids:
        row = rows.get(vid)
        if row:
            row.display_order = order_idx
            order_idx += 1
    db.commit()
    updated = (
        db.query(AlumniVideo)
        .order_by(AlumniVideo.is_featured.desc(), AlumniVideo.display_order.asc(), AlumniVideo.id.asc())
        .all()
    )
    return {"items": [_serialize_alumni_video(r) for r in updated]}


@router.patch("/admin/alumni-videos/{video_id}")
def update_alumni_video(
    video_id: int,
    body: AlumniVideoUpdateRequest,
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    row = db.query(AlumniVideo).filter(AlumniVideo.id == video_id).first()
    if not row:
        raise AppError(404, "VIDEO_NOT_FOUND", "Alumni video not found")

    if body.alumni_name is not None:
        row.alumni_name = body.alumni_name.strip()
    if body.batch_label is not None:
        row.batch_label = body.batch_label.strip()
    if body.current_company is not None:
        row.current_company = body.current_company.strip()
    if body.current_designation is not None:
        row.current_designation = body.current_designation.strip()
    if body.video_url is not None:
        vtype, canonical_url, auto_poster = _classify_and_validate_video_url(body.video_url)
        row.video_type = vtype
        row.video_url = canonical_url
        if not row.poster_url and auto_poster:
            row.poster_url = auto_poster
    if body.poster_url is not None:
        row.poster_url = body.poster_url.strip()
    if body.background_image_url is not None:
        row.background_image_url = body.background_image_url.strip() or DEFAULT_CAMPUS_BG_URL
    if body.display_order is not None:
        row.display_order = body.display_order
    if body.is_featured is not None:
        row.is_featured = body.is_featured
    if body.is_active is not None:
        row.is_active = body.is_active
    if body.source_url is not None:
        row.source_url = body.source_url.strip()
    if body.source_title is not None:
        row.source_title = body.source_title.strip()

    db.commit()
    db.refresh(row)
    return _serialize_alumni_video(row)


@router.delete("/admin/alumni-videos/{video_id}", status_code=204)
def delete_alumni_video(
    video_id: int,
    _admin: User = Depends(require_roles("ADMIN", "TPO")),
    db: Session = Depends(get_db),
):
    row = db.query(AlumniVideo).filter(AlumniVideo.id == video_id).first()
    if not row:
        raise AppError(404, "VIDEO_NOT_FOUND", "Alumni video not found")
    if row.video_type == "uploaded" and row.video_url.startswith("/api/v1/timscdr/alumni-videos/media/"):
        fname = row.video_url.rsplit("/", 1)[-1]
        if re.fullmatch(r"[A-Za-z0-9_.-]+", fname):
            fpath = os.path.join(get_settings().UPLOAD_DIR, "alumni_videos", fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass
    db.delete(row)
    db.commit()
