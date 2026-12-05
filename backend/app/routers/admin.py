import csv
import hashlib
import io
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel, EmailStr, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table as RLTable, TableStyle
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import AppError
from app.core.security import hash_password
from app.models.platform import Announcement, AuditLog, EmailLog, Notification, Prediction
from app.models.recruitment import Application, Company, Drive, Job
from app.models.student import (
    Certification,
    ImportHistory,
    Internship,
    Project,
    Student,
    StudentSkill,
    TpoApprovalRequest,
)
from app.models.user import User
from app.routers.jobs import evaluate_eligibility
from app.routers.students import compute_completeness, serialize_profile
from app.services.roster_service import (
    VALID_DIVISIONS,
    commit_roster_csv,
    preview_roster_csv,
    sync_batch_counts,
)

router = APIRouter(prefix="/admin", tags=["admin-tpo"])

# 5-minute TTL cache for heavy analytics
_ANALYTICS_CACHE: Dict[str, Any] = {"ts": 0.0, "data": None}
CACHE_TTL_SECONDS = 300


def invalidate_analytics_cache() -> None:
    _ANALYTICS_CACHE["ts"] = 0.0
    _ANALYTICS_CACHE["data"] = None


def log_audit(db: Session, actor_id: int, action: str, target_type: str = "", target_id: str = "", details: Optional[dict] = None):
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=str(target_id),
            details=details or {},
        )
    )


class NudgeRequest(BaseModel):
    student_ids: List[int]
    title: str = "TPO Placement Readiness Nudge"
    message: str


class CreateDriveRequest(BaseModel):
    company_id: int
    title: str = Field(..., min_length=2, max_length=180)
    description: str = "Campus placement drive"
    required_skills: List[str] = ["Python", "SQL", "Data Structures & Algorithms"]
    package_lpa: float = Field(..., ge=1.0, le=200.0)
    location: str = "Bengaluru"
    job_type: str = "Full-Time"
    min_cgpa: float = Field(default=6.5, ge=0.0, le=10.0)
    max_backlogs: int = Field(default=0, ge=0, le=20)
    allowed_branches: List[str] = ["CSE", "IT", "ECE"]
    deadline_days: int = Field(default=14, ge=1, le=90)
    drive_date: str
    mode: str = "On-Campus"
    rounds: List[str] = ["Online Assessment", "Technical Round", "HR Round"]


class BulkAppStatusRequest(BaseModel):
    application_ids: List[int]
    status: str
    remarks: str = ""


class AnnouncementRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    body: str = Field(..., min_length=3)
    event_date: Optional[str] = None
    category: str = "Drive"


class AdminStudentCreate(BaseModel):
    roll_no: str = Field(..., min_length=1, max_length=32)
    display_name: str = Field(..., min_length=2, max_length=150)
    batch_division: str = Field(default="A")
    email: Optional[EmailStr] = None
    phone: str = ""
    cgpa: float = Field(default=0.0, ge=0.0, le=10.0)


class AdminStudentUpdate(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    batch_division: Optional[str] = None
    is_active: Optional[bool] = None
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None


class ApprovalDecisionRequest(BaseModel):
    action: str  # approve | reject


@router.get("/analytics")
def get_tpo_analytics(
    batch: str = Query(default=""),
    force_refresh: bool = Query(default=False),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    batch_div = batch.strip().upper()
    now_ts = time.time()
    if (
        not batch_div
        and not force_refresh
        and _ANALYTICS_CACHE["data"]
        and (now_ts - _ANALYTICS_CACHE["ts"]) < CACHE_TTL_SECONDS
    ):
        return _ANALYTICS_CACHE["data"]

    st_query = db.query(Student)
    if batch_div in VALID_DIVISIONS:
        st_query = st_query.filter(Student.batch_division == batch_div)
    total_students = st_query.count()

    app_q = (
        db.query(Application, Job, Company, Student)
        .join(Job, Application.job_id == Job.id)
        .join(Company, Job.company_id == Company.id)
        .join(Student, Application.student_id == Student.user_id)
        .filter(Application.status == "selected")
    )
    if batch_div in VALID_DIVISIONS:
        app_q = app_q.filter(Student.batch_division == batch_div)
    selected_apps = app_q.all()
    placed_student_ids = {s.user_id for _, _, _, s in selected_apps}
    placed_count = len(placed_student_ids)
    placed_pct = round((placed_count / max(1, total_students)) * 100, 1)

    pkgs = [j.package_lpa for _, j, _, _ in selected_apps]
    avg_pkg = round(sum(pkgs) / len(pkgs), 2) if pkgs else 0.0
    max_pkg = round(max(pkgs), 2) if pkgs else 0.0

    # Branch-wise breakdown
    br_q = db.query(Student.branch, func.count(Student.user_id))
    if batch_div in VALID_DIVISIONS:
        br_q = br_q.filter(Student.batch_division == batch_div)
    branch_totals = dict(br_q.group_by(Student.branch).all())
    branch_placed: Dict[str, List[float]] = {}
    for _, job, _, st in selected_apps:
        branch_placed.setdefault(st.branch, []).append(job.package_lpa)

    branch_wise = []
    for br, tot in sorted(branch_totals.items()):
        br_pkgs = branch_placed.get(br, [])
        br_unique = len({st.user_id for _, _, _, st in selected_apps if st.branch == br})
        branch_wise.append({
            "branch": br,
            "total": tot,
            "placed": br_unique,
            "placed_pct": round((br_unique / max(1, tot)) * 100, 1),
            "avg_package": round(sum(br_pkgs) / len(br_pkgs), 2) if br_pkgs else 0.0,
        })

    # Company-wise hires
    comp_map: Dict[str, List[float]] = {}
    for _, job, comp, _ in selected_apps:
        comp_map.setdefault(comp.name, []).append(job.package_lpa)
    company_wise = sorted(
        [
            {"company": k, "hires": len(v), "avg_package": round(sum(v) / len(v), 2)}
            for k, v in comp_map.items()
        ],
        key=lambda x: x["hires"],
        reverse=True,
    )[:10]

    # Funnel counts
    funnel_q = db.query(Application.status, func.count(Application.id)).join(
        Student, Application.student_id == Student.user_id
    )
    if batch_div in VALID_DIVISIONS:
        funnel_q = funnel_q.filter(Student.batch_division == batch_div)
    funnel_counts = dict(funnel_q.group_by(Application.status).all())
    funnel = [
        {"stage": "Applied", "count": sum(funnel_counts.values())},
        {"stage": "Shortlisted", "count": funnel_counts.get("shortlisted", 0) + funnel_counts.get("interview", 0) + funnel_counts.get("selected", 0)},
        {"stage": "Interview", "count": funnel_counts.get("interview", 0) + funnel_counts.get("selected", 0)},
        {"stage": "Selected", "count": funnel_counts.get("selected", 0)},
    ]

    # Monthly trend from applications
    all_apps_q = db.query(Application).join(Student, Application.student_id == Student.user_id)
    if batch_div in VALID_DIVISIONS:
        all_apps_q = all_apps_q.filter(Student.batch_division == batch_div)
    all_apps = all_apps_q.all()
    month_buckets: Dict[str, Dict[str, int]] = {}
    for a in all_apps:
        key = a.applied_at.strftime("%b %Y")
        bucket = month_buckets.setdefault(key, {"month": key, "applications": 0, "offers": 0})
        bucket["applications"] += 1
        if a.status == "selected":
            bucket["offers"] += 1
    monthly_trend = list(month_buckets.values())[-6:]

    # Latest risk count
    pred_q = db.query(Prediction, Student).join(Student, Prediction.student_id == Student.user_id)
    if batch_div in VALID_DIVISIONS:
        pred_q = pred_q.filter(Student.batch_division == batch_div)
    latest_preds = pred_q.order_by(Prediction.id.desc()).all()
    seen_st = set()
    high_risk = 0
    for p, _st in latest_preds:
        if p.student_id not in seen_st:
            seen_st.add(p.student_id)
            if p.risk_level == "High":
                high_risk += 1

    data = {
        "kpis": {
            "total_students": total_students,
            "placed_students": placed_count,
            "placed_pct": placed_pct,
            "avg_package_lpa": avg_pkg,
            "highest_package_lpa": max_pkg,
            "open_jobs": db.query(Job).filter(Job.status == "open").count(),
            "active_drives": db.query(Drive).count(),
            "high_risk_students": high_risk,
        },
        "branch_wise": branch_wise,
        "company_wise": company_wise,
        "funnel": funnel,
        "monthly_trend": monthly_trend,
    }
    if not batch_div:
        _ANALYTICS_CACHE["ts"] = now_ts
        _ANALYTICS_CACHE["data"] = data
    return data


def _student_completeness_map(db: Session) -> Dict[int, int]:
    skills_cnt = dict(db.query(StudentSkill.student_id, func.count(StudentSkill.id)).group_by(StudentSkill.student_id).all())
    proj_cnt = dict(db.query(Project.student_id, func.count(Project.id)).group_by(Project.student_id).all())
    intern_cnt = dict(db.query(Internship.student_id, func.count(Internship.id)).group_by(Internship.student_id).all())
    cert_cnt = dict(db.query(Certification.student_id, func.count(Certification.id)).group_by(Certification.student_id).all())
    rows = db.query(Student, User).join(User, Student.user_id == User.id).all()
    out: Dict[int, int] = {}
    for st, usr in rows:
        comp = compute_completeness(
            st,
            skills_cnt.get(st.user_id, 0),
            proj_cnt.get(st.user_id, 0),
            intern_cnt.get(st.user_id, 0),
            cert_cnt.get(st.user_id, 0),
            bool(usr.email),
        )
        out[st.user_id] = comp.percentage
    return out


@router.get("/students")
def list_students(
    q: str = Query(default=""),
    branch: str = Query(default=""),
    batch: str = Query(default=""),
    claimed: str = Query(default=""),  # claimed | unclaimed | ""
    min_cgpa: float = Query(default=0.0),
    min_completeness: int = Query(default=0),
    risk: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=350),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(Student, User).join(User, Student.user_id == User.id)
    if branch.strip():
        query = query.filter(Student.branch == branch.strip().upper())
    if batch.strip().upper() in VALID_DIVISIONS:
        query = query.filter(Student.batch_division == batch.strip().upper())
    if claimed == "claimed":
        query = query.filter(Student.profile_claimed.is_(True))
    elif claimed == "unclaimed":
        query = query.filter(Student.profile_claimed.is_(False))
    if min_cgpa > 0:
        query = query.filter(Student.cgpa >= min_cgpa)
    if q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            (Student.display_name.ilike(pat))
            | (User.name.ilike(pat))
            | (Student.roll_no.ilike(pat))
            | (User.email.ilike(pat))
        )

    rows = query.order_by(Student.batch_division.asc(), Student.roll_no.asc()).all()

    preds = db.query(Prediction).order_by(Prediction.id.desc()).all()
    pred_map: Dict[int, Prediction] = {}
    for p in preds:
        if p.student_id not in pred_map:
            pred_map[p.student_id] = p

    selected_ids = {
        a.student_id for a in db.query(Application).filter(Application.status == "selected").all()
    }
    comp_map = _student_completeness_map(db)

    filtered = []
    for st, usr in rows:
        pr = pred_map.get(st.user_id)
        r_lvl = pr.risk_level if pr else "Medium"
        if risk.strip() and r_lvl.lower() != risk.strip().lower():
            continue
        comp_pct = comp_map.get(st.user_id, 0)
        if min_completeness > 0 and comp_pct < min_completeness:
            continue
        disp = st.display_name or usr.name
        filtered.append({
            "user_id": st.user_id,
            "name": disp,
            "display_name": disp,
            "email": usr.email,
            "roll_no": st.roll_no,
            "program": st.program,
            "year": st.year,
            "batch_division": st.batch_division,
            "branch": st.branch,
            "passout_year": st.passout_year,
            "profile_claimed": st.profile_claimed,
            "is_active": st.is_active and usr.is_active,
            "completeness_pct": comp_pct,
            "cgpa": st.cgpa,
            "backlogs": st.backlogs,
            "target_role": st.target_role,
            "placed": st.user_id in selected_ids,
            "probability": pr.probability if pr else 50.0,
            "risk_level": r_lvl,
        })

    total = len(filtered)
    start = (page - 1) * page_size
    return {"total": total, "page": page, "page_size": page_size, "items": filtered[start : start + page_size]}


@router.post("/students/import")
async def import_roster_endpoint(
    file: UploadFile = File(...),
    confirm: bool = Query(default=False),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if not (file.filename or "").lower().endswith(".csv"):
        raise AppError(400, "INVALID_FILE_TYPE", "Please upload a .csv roster file")
    content = await file.read()
    if not confirm:
        return preview_roster_csv(db, content)
    res = commit_roster_csv(db, content, admin.id, file.filename or "roster.csv")
    invalidate_analytics_cache()
    return res


@router.get("/students/import-history")
def list_import_history(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(ImportHistory).order_by(ImportHistory.created_at.desc()).limit(30).all()
    user_names = {u.id: u.name for u in db.query(User).filter(User.role == "admin").all()}
    return [
        {
            "id": r.id,
            "imported_by_name": user_names.get(r.imported_by, "CLI / System"),
            "filename": r.filename,
            "total_rows": r.total_rows,
            "inserted_count": r.inserted_count,
            "updated_count": r.updated_count,
            "error_count": r.error_count,
            "batch_counts": r.batch_counts,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/students/export-csv")
def export_students_csv(
    batch: str = Query(default=""),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Student, User).join(User, Student.user_id == User.id)
    batch_div = batch.strip().upper()
    if batch_div in VALID_DIVISIONS:
        q = q.filter(Student.batch_division == batch_div)
    rows = q.order_by(Student.batch_division.asc(), Student.roll_no.asc()).all()
    comp_map = _student_completeness_map(db)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["roll_no", "display_name", "program", "year", "batch_division", "profile_claimed", "cgpa", "completeness_pct"])
    for st, usr in rows:
        writer.writerow([
            st.roll_no,
            st.display_name or usr.name,
            st.program,
            st.year,
            st.batch_division,
            st.profile_claimed,
            st.cgpa,
            comp_map.get(st.user_id, 0),
        ])

    log_audit(db, admin.id, "ROSTER_EXPORT", "students", batch_div or "ALL", {"count": len(rows)})
    db.commit()

    byte_buf = io.BytesIO(buf.getvalue().encode("utf-8"))
    return StreamingResponse(
        byte_buf,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="placeiq_students_export.csv"'},
    )


@router.post("/students", status_code=201)
def create_single_student(
    payload: AdminStudentCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    div = payload.batch_division.strip().upper()
    if div not in VALID_DIVISIONS:
        raise AppError(400, "INVALID_BATCH", "Batch division must be A, B, C, D, or E")
    roll = payload.roll_no.strip()
    if db.query(Student).filter(Student.roll_no == roll).first():
        raise AppError(409, "ROLL_EXISTS", "Roll number already exists")
    email_low = payload.email.lower() if payload.email else None
    if email_low and db.query(User).filter(User.email == email_low).first():
        raise AppError(409, "EMAIL_EXISTS", "Email already exists")

    disp = " ".join(payload.display_name.strip().split())
    usr = User(
        name=disp,
        email=email_low,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role="student",
        is_active=True,
    )
    db.add(usr)
    db.flush()
    st = Student(
        user_id=usr.id,
        roll_no=roll,
        display_name=disp,
        program="MCA",
        year="FY",
        batch_division=div,
        academic_year="2026-27",
        semester=1,
        profile_claimed=False,
        branch="MCA",
        passout_year=2028,
        cgpa=payload.cgpa,
        phone=payload.phone.strip(),
    )
    db.add(st)
    db.flush()
    sync_batch_counts(db)
    log_audit(db, admin.id, "CREATE_STUDENT", "student", str(usr.id), {"batch_division": div})
    db.commit()
    invalidate_analytics_cache()
    return {"user_id": usr.id, "roll_no": st.roll_no, "batch_division": st.batch_division}


@router.patch("/students/{student_id}")
def update_student_admin(
    student_id: int,
    payload: AdminStudentUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    st = db.query(Student).filter(Student.user_id == student_id).first()
    usr = db.query(User).filter(User.id == student_id).first()
    if not st or not usr:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found")

    changes: Dict[str, Any] = {}
    if payload.display_name is not None:
        disp = " ".join(payload.display_name.strip().split())
        st.display_name = disp
        usr.name = disp
        changes["display_name_updated"] = True
    if payload.batch_division is not None:
        div = payload.batch_division.strip().upper()
        if div not in VALID_DIVISIONS:
            raise AppError(400, "INVALID_BATCH", "Batch division must be A, B, C, D, or E")
        changes["batch_moved"] = f"{st.batch_division}->{div}"
        st.batch_division = div
    if payload.is_active is not None:
        st.is_active = payload.is_active
        usr.is_active = payload.is_active
        changes["is_active"] = payload.is_active
    if payload.cgpa is not None:
        st.cgpa = payload.cgpa
        changes["cgpa"] = payload.cgpa
    if payload.phone is not None:
        st.phone = payload.phone.strip()
        changes["phone_updated"] = True
    if payload.email is not None:
        email_low = payload.email.lower()
        conflict = db.query(User).filter(User.email == email_low, User.id != usr.id).first()
        if conflict:
            raise AppError(409, "EMAIL_EXISTS", "Email already in use")
        usr.email = email_low
        changes["email_updated"] = True

    db.flush()
    sync_batch_counts(db)
    log_audit(db, admin.id, "UPDATE_STUDENT", "student", str(student_id), changes)
    db.commit()
    invalidate_analytics_cache()
    return {"user_id": student_id, "batch_division": st.batch_division, "is_active": st.is_active}


@router.get("/batches")
def list_batches_overview(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    sync_batch_counts(db)
    db.commit()
    comp_map = _student_completeness_map(db)
    students = db.query(Student).all()

    out = []
    for div in sorted(VALID_DIVISIONS):
        group = [s for s in students if s.batch_division == div and s.program == "MCA" and s.year == "FY"]
        total = len(group)
        activated = sum(1 for s in group if s.profile_claimed)
        completed = sum(1 for s in group if comp_map.get(s.user_id, 0) >= 80)
        avg_comp = round(sum(comp_map.get(s.user_id, 0) for s in group) / max(1, total), 1)
        out.append({
            "division": div,
            "program": "MCA",
            "year": "FY",
            "total": total,
            "activated": activated,
            "unactivated": total - activated,
            "profile_completed": completed,
            "avg_completeness": avg_comp,
        })
    return out


@router.get("/batches/{division}")
def get_batch_detail(
    division: str,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    div = division.strip().upper()
    if div not in VALID_DIVISIONS:
        raise AppError(400, "INVALID_BATCH", "Division must be A, B, C, D, or E")
    comp_map = _student_completeness_map(db)
    rows = (
        db.query(Student, User)
        .join(User, Student.user_id == User.id)
        .filter(Student.batch_division == div, Student.program == "MCA", Student.year == "FY")
        .order_by(Student.roll_no.asc())
        .all()
    )
    items = [
        {
            "user_id": st.user_id,
            "roll_no": st.roll_no,
            "display_name": st.display_name or usr.name,
            "email": usr.email,
            "profile_claimed": st.profile_claimed,
            "is_active": st.is_active,
            "cgpa": st.cgpa,
            "completeness_pct": comp_map.get(st.user_id, 0),
        }
        for st, usr in rows
    ]
    total = len(items)
    activated = sum(1 for i in items if i["profile_claimed"])
    return {
        "division": div,
        "program": "MCA",
        "year": "FY",
        "total": total,
        "activated": activated,
        "unactivated": total - activated,
        "avg_completeness": round(sum(i["completeness_pct"] for i in items) / max(1, total), 1),
        "students": items,
    }


@router.post("/batches/{division}/remind")
def remind_unactivated_batch(
    division: str,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    div = division.strip().upper()
    if div not in VALID_DIVISIONS:
        raise AppError(400, "INVALID_BATCH", "Division must be A, B, C, D, or E")
    rows = (
        db.query(Student, User)
        .join(User, Student.user_id == User.id)
        .filter(Student.batch_division == div, Student.profile_claimed.is_(False))
        .all()
    )
    for st, usr in rows:
        db.add(
            Notification(
                user_id=usr.id,
                title=f"Activate Your PlaceIQ MCA FY Batch {div} Account",
                body="Visit /activate and verify your roll number to complete your placement profile.",
                type="reminder",
            )
        )
        if usr.email:
            db.add(
                EmailLog(
                    to_email=usr.email,
                    subject=f"PlaceIQ Activation Reminder - MCA FY Batch {div}",
                    body="Please activate your PlaceIQ account via the Student Activation portal.",
                )
            )
    log_audit(db, admin.id, "REMIND_UNACTIVATED_BATCH", "batch", div, {"count": len(rows)})
    db.commit()
    return {"division": div, "reminded_count": len(rows)}


@router.get("/approvals")
def list_tpo_approvals(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(TpoApprovalRequest, Student)
        .join(Student, TpoApprovalRequest.student_id == Student.user_id)
        .order_by(TpoApprovalRequest.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "roll_no": st.roll_no,
            "display_name": st.display_name,
            "batch_division": st.batch_division,
            "requested_email": r.requested_email,
            "requested_phone": r.requested_phone,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r, st in rows
    ]


@router.post("/approvals/{req_id}/decide")
def decide_tpo_approval(
    req_id: int,
    payload: ApprovalDecisionRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    req = db.query(TpoApprovalRequest).filter(TpoApprovalRequest.id == req_id).first()
    if not req:
        raise AppError(404, "APPROVAL_NOT_FOUND", "Approval request not found")
    if payload.action not in ("approve", "reject"):
        raise AppError(400, "INVALID_ACTION", "Action must be approve or reject")

    settings = get_settings()
    code = ""
    if payload.action == "approve":
        code = f"{secrets.randbelow(900000) + 100000}"
        req.status = "approved"
        req.approval_token_hash = hashlib.sha256(f"{settings.NAME_HASH_SALT}:{code}".encode("utf-8")).hexdigest()
        db.add(
            EmailLog(
                to_email=req.requested_email,
                subject="PlaceIQ TPO Activation Approval Code",
                body=f"Your TPO-approved one-time activation code is {code}.",
            )
        )
    else:
        req.status = "rejected"

    req.decided_by = admin.id
    req.decided_at = datetime.now(timezone.utc)
    log_audit(db, admin.id, f"TPO_APPROVAL_{req.status.upper()}", "approval", str(req_id))
    db.commit()
    return {"id": req.id, "status": req.status, "approval_code": code if settings.ENVIRONMENT == "development" else None}


@router.get("/students/{student_id}")
def get_student_detail(
    student_id: int,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == student_id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student not found")
    return serialize_profile(db, student)


@router.post("/students/import-csv")
async def import_students_csv(
    file: UploadFile = File(...),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if not (file.filename or "").lower().endswith(".csv"):
        raise AppError(400, "INVALID_FILE_TYPE", "Please upload a .csv file")

    raw = await file.read()
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"name", "email", "roll_no", "branch", "batch", "cgpa"}
    if not reader.fieldnames or not required_cols.issubset({c.strip().lower() for c in reader.fieldnames}):
        raise AppError(400, "INVALID_CSV_HEADERS", f"CSV must include columns: {', '.join(sorted(required_cols))}")

    default_hash = hash_password("Student@123")
    imported = 0
    errors: List[Dict[str, Any]] = []

    for row_num, raw_row in enumerate(reader, start=2):
        row = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        email = row.get("email", "").lower()
        roll_no = row.get("roll_no", "")
        name = row.get("name", "")
        branch = row.get("branch", "CSE").upper()

        if not name or not email or not roll_no:
            errors.append({"row": row_num, "email": email, "reason": "Missing required name, email, or roll_no"})
            continue
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors.append({"row": row_num, "email": email, "reason": "Invalid email format"})
            continue
        try:
            cgpa = float(row.get("cgpa", ""))
            if cgpa < 0 or cgpa > 10:
                raise ValueError()
        except ValueError:
            errors.append({"row": row_num, "email": email, "reason": "CGPA must be a number between 0 and 10"})
            continue
        try:
            passout = int(row.get("batch", "2026"))
        except ValueError:
            errors.append({"row": row_num, "email": email, "reason": "Batch must be a valid year integer"})
            continue
        try:
            backlogs = int(row.get("backlogs", "0") or 0)
        except ValueError:
            errors.append({"row": row_num, "email": email, "reason": "Backlogs must be an integer"})
            continue

        if db.query(User).filter(User.email == email).first():
            errors.append({"row": row_num, "email": email, "reason": "Duplicate email already exists"})
            continue
        if db.query(Student).filter(Student.roll_no == roll_no).first():
            errors.append({"row": row_num, "email": email, "reason": f"Duplicate roll_no '{roll_no}' already exists"})
            continue

        usr = User(name=name, email=email, password_hash=default_hash, role="student", is_active=True)
        db.add(usr)
        db.flush()
        db.add(
            Student(
                user_id=usr.id,
                roll_no=roll_no,
                display_name=name,
                branch=branch,
                passout_year=passout,
                profile_claimed=True,
                cgpa=cgpa,
                backlogs=backlogs,
                tenth_pct=float(row.get("tenth_pct", "75") or 75),
                twelfth_pct=float(row.get("twelfth_pct", "75") or 75),
            )
        )
        imported += 1

    log_audit(db, admin.id, "CSV_IMPORT_STUDENTS", "student", "bulk", {"imported": imported, "errors": len(errors)})
    db.commit()
    invalidate_analytics_cache()

    return {"imported_count": imported, "error_count": len(errors), "errors": errors}


@router.get("/at-risk")
def list_at_risk_students(
    batch: str = Query(default=""),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    preds = db.query(Prediction).order_by(Prediction.id.desc()).all()
    latest: Dict[int, Prediction] = {}
    for p in preds:
        if p.student_id not in latest:
            latest[p.student_id] = p

    q = db.query(Student, User).join(User, Student.user_id == User.id)
    batch_div = batch.strip().upper()
    if batch_div in VALID_DIVISIONS:
        q = q.filter(Student.batch_division == batch_div)
    rows = q.all()
    at_risk = []
    for st, usr in rows:
        pr = latest.get(st.user_id)
        if not pr or pr.risk_level not in ("High", "Medium"):
            continue
        interventions = []
        if st.backlogs > 0:
            interventions.append("Enroll in Backlog Clearance Clinic")
        if st.cgpa < 7.0:
            interventions.append("Target 6.5+ CGPA eligible service & core companies")
        interventions.append("Assign 2-week DSA + Mock Interview Mentorship")
        at_risk.append({
            "user_id": st.user_id,
            "name": st.display_name or usr.name,
            "email": usr.email,
            "roll_no": st.roll_no,
            "batch_division": st.batch_division,
            "branch": st.branch,
            "cgpa": st.cgpa,
            "backlogs": st.backlogs,
            "probability": pr.probability,
            "risk_level": pr.risk_level,
            "interventions": interventions,
        })

    at_risk.sort(key=lambda x: x["probability"])
    return at_risk


@router.post("/nudge")
def send_bulk_nudge(
    payload: NudgeRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    sent = 0
    for sid in payload.student_ids:
        usr = db.query(User).filter(User.id == sid).first()
        if usr:
            db.add(Notification(user_id=usr.id, title=payload.title, body=payload.message, type="nudge"))
            db.add(EmailLog(to_email=usr.email, subject=payload.title, body=payload.message))
            sent += 1
    log_audit(db, admin.id, "BULK_NUDGE", "student", "bulk", {"count": sent})
    db.commit()
    return {"notified_count": sent}


@router.get("/companies")
def list_companies(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "industry": c.industry} for c in db.query(Company).order_by(Company.name).all()]


@router.get("/drives")
def list_drives(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Drive, Job, Company)
        .join(Job, Drive.job_id == Job.id)
        .join(Company, Job.company_id == Company.id)
        .order_by(Drive.drive_date.asc())
        .all()
    )
    all_students = db.query(Student).all()
    results = []
    for drv, job, comp in rows:
        elig_cnt = sum(1 for st in all_students if evaluate_eligibility(st, job)["eligible"])
        app_cnt = db.query(Application).filter(Application.job_id == job.id).count()
        results.append({
            "id": drv.id,
            "job_id": job.id,
            "company_name": comp.name,
            "job_title": job.title,
            "package_lpa": job.package_lpa,
            "min_cgpa": job.min_cgpa,
            "max_backlogs": job.max_backlogs,
            "allowed_branches": job.allowed_branches,
            "drive_date": drv.drive_date.isoformat(),
            "mode": drv.mode,
            "rounds": drv.rounds,
            "status": drv.status,
            "eligible_students_count": elig_cnt,
            "applications_count": app_cnt,
        })
    return results


@router.post("/drives", status_code=201)
def create_drive_and_notify(
    payload: CreateDriveRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    comp = db.query(Company).filter(Company.id == payload.company_id).first()
    if not comp:
        raise AppError(404, "COMPANY_NOT_FOUND", "Company not found")

    now = datetime.now(timezone.utc)
    try:
        drive_dt = datetime.fromisoformat(payload.drive_date.replace("Z", "+00:00"))
        if drive_dt.tzinfo is None:
            drive_dt = drive_dt.replace(tzinfo=timezone.utc)
    except Exception:
        drive_dt = now + timedelta(days=7)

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
        status="open",
    )
    db.add(job)
    db.flush()

    drive = Drive(
        job_id=job.id,
        drive_date=drive_dt,
        mode=payload.mode,
        rounds=payload.rounds,
        status="scheduled",
    )
    db.add(drive)
    db.flush()

    # Auto-list & auto-notify eligible students
    students = db.query(Student, User).join(User, Student.user_id == User.id).all()
    eligible_students = []
    for st, usr in students:
        if evaluate_eligibility(st, job)["eligible"]:
            eligible_students.append({"user_id": st.user_id, "name": usr.name, "roll_no": st.roll_no})
            db.add(
                Notification(
                    user_id=usr.id,
                    title=f"New Eligible Drive: {comp.name} ({job.title})",
                    body=f"Package: {job.package_lpa} LPA · Drive on {drive_dt.strftime('%Y-%m-%d')} ({payload.mode}). Apply now!",
                    type="drive",
                )
            )
            db.add(
                EmailLog(
                    to_email=usr.email,
                    subject=f"PlaceIQ Drive Alert: {comp.name} - {job.title}",
                    body=f"You are eligible for {job.title} at {comp.name}. Min CGPA: {job.min_cgpa}.",
                )
            )

    log_audit(
        db,
        admin.id,
        "CREATE_DRIVE",
        "drive",
        str(drive.id),
        {"job_title": job.title, "notified_eligible": len(eligible_students)},
    )
    db.commit()
    invalidate_analytics_cache()

    return {
        "drive_id": drive.id,
        "job_id": job.id,
        "eligible_notified_count": len(eligible_students),
        "eligible_sample": eligible_students[:15],
    }


@router.get("/drives/{drive_id}/applications")
def get_drive_applications(
    drive_id: int,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    drv = db.query(Drive).filter(Drive.id == drive_id).first()
    if not drv:
        raise AppError(404, "DRIVE_NOT_FOUND", "Drive not found")
    rows = (
        db.query(Application, Student, User)
        .join(Student, Application.student_id == Student.user_id)
        .join(User, Student.user_id == User.id)
        .filter(Application.job_id == drv.job_id)
        .order_by(Application.match_score.desc())
        .all()
    )
    return [
        {
            "application_id": a.id,
            "student_id": s.user_id,
            "name": u.name,
            "roll_no": s.roll_no,
            "branch": s.branch,
            "cgpa": s.cgpa,
            "match_score": a.match_score,
            "status": a.status,
            "remarks": a.remarks,
        }
        for a, s, u in rows
    ]


@router.patch("/drives/bulk-status")
def bulk_update_applications(
    payload: BulkAppStatusRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("applied", "shortlisted", "interview", "selected", "rejected"):
        raise AppError(400, "INVALID_STATUS", "Invalid application status")

    updated = 0
    for aid in payload.application_ids:
        app = db.query(Application).filter(Application.id == aid).first()
        if app:
            app.status = payload.status
            if payload.remarks:
                app.remarks = payload.remarks
            job = db.query(Job).filter(Job.id == app.job_id).first()
            db.add(
                Notification(
                    user_id=app.student_id,
                    title=f"Application Update: {job.title if job else 'Campus Drive'}",
                    body=f"Your status has been updated to {payload.status.upper()} by the Placement Cell.",
                    type="application",
                )
            )
            updated += 1
    log_audit(db, admin.id, "BULK_UPDATE_APPS", "application", "bulk", {"status": payload.status, "count": updated})
    db.commit()
    invalidate_analytics_cache()
    return {"updated_count": updated}


@router.get("/reports/export")
def export_report(
    format: str = Query(default="xlsx"),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    analytics = get_tpo_analytics(batch="", force_refresh=True, _admin=admin, db=db)
    log_audit(db, admin.id, "EXPORT_REPORT", "report", format)
    db.commit()

    if format == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Placement Summary"
        ws.append(["PlaceIQ Placement Summary Report"])
        ws.append([])
        for k, v in analytics["kpis"].items():
            ws.append([k.replace("_", " ").title(), v])

        ws_br = wb.create_sheet("Branch Wise")
        ws_br.append(["Branch", "Total Students", "Placed", "Placed %", "Avg LPA"])
        for row in analytics["branch_wise"]:
            ws_br.append([row["branch"], row["total"], row["placed"], row["placed_pct"], row["avg_package"]])

        ws_co = wb.create_sheet("Company Wise")
        ws_co.append(["Company", "Total Hires", "Avg LPA"])
        for row in analytics["company_wise"]:
            ws_co.append([row["company"], row["hires"], row["avg_package"]])

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="PlaceIQ_Placement_Report.xlsx"'},
        )

    # PDF export
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("PlaceIQ — Official Campus Placement Report", styles["Title"]),
        Spacer(1, 10),
        Paragraph("Executive KPIs", styles["Heading2"]),
    ]
    kpi_rows = [["Metric", "Value"]] + [
        [k.replace("_", " ").title(), str(v)] for k, v in analytics["kpis"].items()
    ]
    t1 = RLTable(kpi_rows, colWidths=[220, 150])
    t1.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#FFE04D"))]))
    story.append(t1)
    story.append(Spacer(1, 14))
    story.append(Paragraph("Branch-Wise Breakdown", styles["Heading2"]))
    br_rows = [["Branch", "Total", "Placed", "Placed %", "Avg LPA"]] + [
        [r["branch"], str(r["total"]), str(r["placed"]), f"{r['placed_pct']}%", str(r["avg_package"])]
        for r in analytics["branch_wise"]
    ]
    t2 = RLTable(br_rows, colWidths=[80, 70, 70, 80, 80])
    t2.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EBE4D4"))]))
    story.append(t2)
    doc.build(story)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="PlaceIQ_Placement_Report.pdf"'},
    )


@router.get("/announcements")
def list_announcements(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Announcement).order_by(Announcement.created_at.desc()).limit(20).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "body": a.body,
            "event_date": a.event_date.isoformat() if a.event_date else None,
            "category": a.category,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/announcements", status_code=201)
def create_announcement(
    payload: AnnouncementRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ev_dt = None
    if payload.event_date:
        try:
            ev_dt = datetime.fromisoformat(payload.event_date.replace("Z", "+00:00"))
        except Exception:
            ev_dt = None
    item = Announcement(
        title=payload.title,
        body=payload.body,
        event_date=ev_dt,
        category=payload.category,
        created_by=admin.id,
    )
    db.add(item)
    log_audit(db, admin.id, "CREATE_ANNOUNCEMENT", "announcement", payload.title)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "title": item.title}


@router.get("/audit-logs")
def get_audit_logs(_admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(30).all()
    return [
        {
            "id": log.id,
            "actor_user_id": log.actor_user_id,
            "action": log.action,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "details": log.details,
            "created_at": log.created_at.isoformat(),
        }
        for log in rows
    ]
