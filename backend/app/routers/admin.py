import csv
import hashlib
import io
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.core.security import (
    hash_password,
    normalize_and_validate_gmail,
    reset_password_history,
    verify_password,
)
from app.models.platform import AuditLog, EmailLog
from app.models.student import Student
from app.models.user import Invite, SystemSetting, TpoProfile, User, UserSession
from app.services.email_service import (
    build_invite_email_template,
    create_email_log_entry,
    deliver_email_with_retries,
    get_email_provider,
)
from app.services.otp_service import create_and_send_otp

router = APIRouter(prefix="/admin", tags=["admin"])


def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "") or "unknown"


def _hash_token(raw: str) -> str:
    settings = get_settings()
    return hashlib.sha256(f"{settings.OTP_HMAC_SECRET}:{raw}".encode("utf-8")).hexdigest()


def _verify_step_up(admin: User, admin_password: str) -> None:
    if not admin_password or not verify_password(admin_password, admin.password_hash):
        raise AppError(403, "STEP_UP_FAILED", "Admin password verification failed. Step-up authentication required.")


def _revoke_all_user_sessions(db: Session, user: User) -> int:
    now = datetime.now(timezone.utc)
    user.token_version = (user.token_version or 1) + 1
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .all()
    )
    for r in rows:
        r.revoked_at = now
    return len(rows)


def _ensure_not_self_or_last_admin(db: Session, actor: User, target: User, action_label: str) -> None:
    if target.id == actor.id:
        raise AppError(400, "SELF_ACTION_FORBIDDEN", f"Admins cannot {action_label} their own account.")
    if target.role == "ADMIN":
        active_admins = (
            db.query(User)
            .filter(User.role == "ADMIN", User.status == "ACTIVE", User.is_active.is_(True))
            .count()
        )
        if active_admins <= 1:
            raise AppError(400, "LAST_ADMIN_PROTECTED", "Cannot disable or delete the last active Admin account.")


class CreateTpoRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    designation: str = Field(default="Placement Officer", min_length=2, max_length=120)
    department: str = Field(default="Training & Placement", min_length=2, max_length=120)
    phone: str = Field(default="", max_length=32)
    email: EmailStr


class StatusUpdateRequest(BaseModel):
    status: str = Field(..., min_length=4, max_length=16)  # ACTIVE | DISABLED


class StepUpConfirmRequest(BaseModel):
    admin_password: str = Field(..., min_length=1, max_length=128)


class SystemSettingsUpdate(BaseModel):
    otp_expiry_minutes: int = Field(default=5, ge=1, le=30)
    admin_otp_expiry_minutes: int = Field(default=3, ge=1, le=15)
    max_otps_per_email_per_hour: int = Field(default=5, ge=1, le=50)
    max_otps_per_ip_per_day: int = Field(default=20, ge=5, le=200)
    maintenance_mode: bool = False
    admin_password: str = Field(..., min_length=1, max_length=128)


def _send_tpo_invite_email(
    db: Session,
    email: str,
    invited_by_id: int,
    background_tasks: BackgroundTasks,
) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    # Invalidate any prior unused invites for this email
    olds = db.query(Invite).filter(Invite.email == email, Invite.used_at.is_(None)).all()
    for o in olds:
        o.used_at = now

    raw_token = secrets.token_urlsafe(32)
    db.add(
        Invite(
            email=email,
            role="TPO",
            token_hash=_hash_token(raw_token),
            invited_by=invited_by_id,
            expires_at=now + timedelta(hours=24),
        )
    )
    invite_url = f"{settings.FRONTEND_URL.rstrip('/')}/accept-invite?token={raw_token}"
    tmpl = build_invite_email_template(invite_url=invite_url, role="TPO", app_name=settings.APP_NAME)
    log_entry = create_email_log_entry(db, email, tmpl.subject, "tpo_invite")
    db.commit()

    prov = get_email_provider()
    background_tasks.add_task(
        deliver_email_with_retries,
        log_id=log_entry.id,
        to_email=email,
        subject=tmpl.subject,
        html_body=tmpl.html_body,
        text_body=tmpl.text_body,
        provider=prov,
    )


@router.post("/tpo", status_code=201)
def create_tpo(
    payload: CreateTpoRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    clean_gmail = normalize_and_validate_gmail(payload.email)
    if db.query(User).filter(User.email == clean_gmail).first():
        raise AppError(409, "EMAIL_EXISTS", "An account with this Gmail already exists.")

    unusable_hash = hash_password(secrets.token_urlsafe(24) + "!A1a")
    tpo_user = User(
        name=payload.name.strip(),
        email=clean_gmail,
        password_hash=unusable_hash,
        role="TPO",
        status="INVITED",
        is_active=False,
        is_email_verified=False,
    )
    db.add(tpo_user)
    db.flush()

    db.add(
        TpoProfile(
            user_id=tpo_user.id,
            designation=payload.designation.strip(),
            department=payload.department.strip(),
            phone=payload.phone.strip(),
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="TPO_CREATED",
            target_type="users",
            target_id=str(tpo_user.id),
            ip_address=_client_ip(request)[:64],
            details={"department": payload.department.strip()},
        )
    )
    _send_tpo_invite_email(db, clean_gmail, admin.id, background_tasks)
    db.refresh(tpo_user)

    return {
        "id": tpo_user.id,
        "name": tpo_user.name,
        "email": tpo_user.email,
        "role": tpo_user.role,
        "status": tpo_user.status,
    }


@router.get("/tpo")
def list_tpos(
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(User, TpoProfile)
        .outerjoin(TpoProfile, TpoProfile.user_id == User.id)
        .filter(User.role == "TPO")
        .order_by(User.created_at.desc())
        .all()
    )
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "status": u.status,
            "is_active": u.is_active,
            "is_email_verified": u.is_email_verified,
            "designation": prof.designation if prof else "Placement Officer",
            "department": prof.department if prof else "Training & Placement",
            "phone": prof.phone if prof else "",
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "created_at": u.created_at.isoformat(),
        }
        for u, prof in rows
    ]


@router.patch("/tpo/{user_id}/status")
def update_tpo_status(
    user_id: int,
    payload: StatusUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id, User.role == "TPO").first()
    if not target:
        raise AppError(404, "TPO_NOT_FOUND", "TPO account not found")
    new_status = payload.status.strip().upper()
    if new_status not in ("ACTIVE", "DISABLED"):
        raise AppError(400, "INVALID_STATUS", "Status must be ACTIVE or DISABLED")

    if new_status == "ACTIVE" and target.status == "INVITED":
        raise AppError(400, "INVITE_PENDING", "TPO must set their own password via the invite email first.")

    target.status = new_status
    target.is_active = new_status == "ACTIVE"
    if new_status == "DISABLED":
        _revoke_all_user_sessions(db, target)
    else:
        target.failed_login_count = 0
        target.locked_until = None

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="TPO_STATUS_CHANGED",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={"status": new_status},
        )
    )
    db.commit()
    return {"id": target.id, "status": target.status, "is_active": target.is_active}


@router.post("/tpo/{user_id}/resend-invite")
def resend_tpo_invite(
    user_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id, User.role == "TPO").first()
    if not target or not target.email:
        raise AppError(404, "TPO_NOT_FOUND", "TPO account not found")
    if target.status == "ACTIVE":
        raise AppError(400, "ALREADY_ACTIVE", "TPO account is already active.")

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="TPO_INVITE_RESENT",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={},
        )
    )
    _send_tpo_invite_email(db, target.email, admin.id, background_tasks)
    return {"message": "Invite email resent (valid for 24 hours)."}


@router.delete("/tpo/{user_id}")
def delete_tpo(
    user_id: int,
    payload: StepUpConfirmRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    target = db.query(User).filter(User.id == user_id, User.role == "TPO").first()
    if not target:
        raise AppError(404, "TPO_NOT_FOUND", "TPO account not found")

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="TPO_DELETED",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={},
        )
    )
    db.delete(target)
    db.commit()
    return {"message": "TPO account permanently deleted."}


@router.get("/users")
def list_all_users(
    q: str = Query(default=""),
    role: str = Query(default=""),
    status: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    query = db.query(User, Student).outerjoin(Student, Student.user_id == User.id)
    if role.strip():
        query = query.filter(User.role == role.strip().upper())
    if status.strip():
        query = query.filter(User.status == status.strip().upper())
    if q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            (User.name.ilike(pat)) | (User.email.ilike(pat)) | (Student.roll_no.ilike(pat))
        )
    total = query.count()
    rows = query.order_by(User.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "status": u.status,
                "is_active": u.is_active,
                "is_email_verified": u.is_email_verified,
                "roll_no": st.roll_no if st else None,
                "batch_division": st.batch_division if st else None,
                "profile_claimed": st.profile_claimed if st else None,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
            for u, st in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    payload: StatusUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise AppError(404, "USER_NOT_FOUND", "User not found")
    new_status = payload.status.strip().upper()
    if new_status not in ("ACTIVE", "DISABLED"):
        raise AppError(400, "INVALID_STATUS", "Status must be ACTIVE or DISABLED")

    if new_status == "DISABLED":
        _ensure_not_self_or_last_admin(db, admin, target, "disable")
        _revoke_all_user_sessions(db, target)
    else:
        target.failed_login_count = 0
        target.locked_until = None

    target.status = new_status
    target.is_active = new_status == "ACTIVE"
    if target.role == "STUDENT" and target.student:
        target.student.is_active = new_status == "ACTIVE"

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="USER_STATUS_CHANGED",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={"role": target.role, "status": new_status},
        )
    )
    db.commit()
    return {"id": target.id, "status": target.status, "is_active": target.is_active}


@router.delete("/users/{user_id}")
def delete_user_admin(
    user_id: int,
    payload: StepUpConfirmRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise AppError(404, "USER_NOT_FOUND", "User not found")
    _ensure_not_self_or_last_admin(db, admin, target, "delete")

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="USER_DELETED",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={"role": target.role},
        )
    )
    db.delete(target)
    db.commit()
    return {"message": "User permanently deleted."}


@router.post("/users/{user_id}/trigger-reset")
def trigger_user_password_reset(
    user_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target or not target.email:
        raise AppError(404, "USER_NOT_FOUND", "User has no verified Gmail address.")

    create_and_send_otp(
        db=db,
        user=target,
        purpose="reset_password",
        to_email=target.email,
        ip_address=_client_ip(request),
        background_tasks=background_tasks,
        enforce_cooldown=False,
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="ADMIN_TRIGGERED_PASSWORD_RESET",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={},
        )
    )
    db.commit()
    return {"message": "Password reset OTP emailed to user."}


@router.post("/users/{user_id}/force-logout")
def force_logout_user(
    user_id: int,
    payload: StepUpConfirmRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise AppError(404, "USER_NOT_FOUND", "User not found")
    revoked = _revoke_all_user_sessions(db, target)
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="FORCE_LOGOUT_USER",
            target_type="users",
            target_id=str(target.id),
            ip_address=_client_ip(request)[:64],
            details={"sessions_revoked": revoked},
        )
    )
    db.commit()
    return {"message": "User signed out from all active sessions.", "sessions_revoked": revoked}


@router.post("/force-logout-all")
def force_logout_everyone(
    payload: StepUpConfirmRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    now = datetime.now(timezone.utc)
    all_users = db.query(User).all()
    for u in all_users:
        u.token_version = (u.token_version or 1) + 1
    active_sessions = db.query(UserSession).filter(UserSession.revoked_at.is_(None)).all()
    for s in active_sessions:
        s.revoked_at = now
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="FORCE_LOGOUT_ALL",
            target_type="sessions",
            target_id="ALL",
            ip_address=_client_ip(request)[:64],
            details={"sessions_revoked": len(active_sessions)},
        )
    )
    db.commit()
    return {"message": "All sessions signed out across platform.", "sessions_revoked": len(active_sessions)}


@router.post("/students/{user_id}/unlink-roll")
def unlink_student_roll(
    user_id: int,
    payload: StepUpConfirmRequest,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    st = db.query(Student).filter(Student.user_id == user_id).first()
    usr = db.query(User).filter(User.id == user_id, User.role == "STUDENT").first()
    if not st or not usr:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student roster record not found")

    _revoke_all_user_sessions(db, usr)
    st.profile_claimed = False
    usr.email = None
    usr.is_email_verified = False
    usr.email_verified_at = None
    usr.password_hash = hash_password(secrets.token_urlsafe(24) + "!A1a")
    usr.name = st.display_name or usr.name
    reset_password_history(db, usr, "")

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="STUDENT_ROLL_UNLINKED",
            target_type="students",
            target_id=str(usr.id),
            ip_address=_client_ip(request)[:64],
            details={"batch": st.batch_division},
        )
    )
    db.commit()
    return {"message": "Roll number unlinked and reset to unclaimed roster status."}


@router.get("/audit-logs")
def get_audit_logs(
    action: str = Query(default=""),
    actor_user_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action.strip():
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if actor_user_id is not None:
        q = q.filter(AuditLog.actor_user_id == actor_user_id)
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "actor_user_id": log.actor_user_id,
            "action": log.action,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "ip_address": log.ip_address,
            "details": log.details,
            "created_at": log.created_at.isoformat(),
        }
        for log in rows
    ]


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    action: str = Query(default=""),
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action.strip():
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    rows = q.order_by(AuditLog.created_at.desc()).limit(2000).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "actor_user_id", "action", "target_type", "target_id", "ip_address", "details", "created_at"])
    for log in rows:
        writer.writerow([
            log.id,
            log.actor_user_id,
            log.action,
            log.target_type,
            log.target_id,
            log.ip_address,
            str(log.details or {}),
            log.created_at.isoformat(),
        ])

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="AUDIT_LOGS_EXPORTED",
            target_type="audit_logs",
            target_id="CSV",
            details={"count": len(rows)},
        )
    )
    db.commit()

    byte_buf = io.BytesIO(buf.getvalue().encode("utf-8"))
    return StreamingResponse(
        byte_buf,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="placeiq_audit_logs.csv"'},
    )


@router.get("/email-logs")
def get_email_delivery_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    """Email / OTP delivery status log (never contains plain OTPs or raw full emails)."""
    rows = db.query(EmailLog).order_by(EmailLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": e.id,
            "to_email_masked": e.to_email,
            "subject": e.subject,
            "provider": e.provider,
            "delivery_status": e.delivery_status,
            "attempts": e.attempts,
            "last_error": e.last_error,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@router.get("/settings")
def get_system_settings(
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    row = db.query(SystemSetting).filter(SystemSetting.id == 1).first()
    if not row:
        return {
            "otp_expiry_minutes": settings.OTP_EXPIRY_MINUTES,
            "admin_otp_expiry_minutes": settings.ADMIN_OTP_EXPIRY_MINUTES,
            "max_otps_per_email_per_hour": 5,
            "max_otps_per_ip_per_day": 20,
            "maintenance_mode": False,
        }
    return {
        "otp_expiry_minutes": row.otp_expiry_minutes,
        "admin_otp_expiry_minutes": row.admin_otp_expiry_minutes,
        "max_otps_per_email_per_hour": row.max_otps_per_email_per_hour,
        "max_otps_per_ip_per_day": row.max_otps_per_ip_per_day,
        "maintenance_mode": row.maintenance_mode,
        "updated_at": row.updated_at.isoformat(),
    }


@router.put("/settings")
def update_system_settings(
    payload: SystemSettingsUpdate,
    request: Request,
    admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _verify_step_up(admin, payload.admin_password)
    row = db.query(SystemSetting).filter(SystemSetting.id == 1).first()
    now = datetime.now(timezone.utc)
    if not row:
        row = SystemSetting(id=1)
        db.add(row)
    row.otp_expiry_minutes = payload.otp_expiry_minutes
    row.admin_otp_expiry_minutes = payload.admin_otp_expiry_minutes
    row.max_otps_per_email_per_hour = payload.max_otps_per_email_per_hour
    row.max_otps_per_ip_per_day = payload.max_otps_per_ip_per_day
    row.maintenance_mode = payload.maintenance_mode
    row.updated_at = now
    row.updated_by = admin.id

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="SYSTEM_SETTINGS_UPDATED",
            target_type="system_settings",
            target_id="1",
            ip_address=_client_ip(request)[:64],
            details={
                "otp_expiry_minutes": payload.otp_expiry_minutes,
                "admin_otp_expiry_minutes": payload.admin_otp_expiry_minutes,
                "maintenance_mode": payload.maintenance_mode,
            },
        )
    )
    db.commit()
    return {
        "otp_expiry_minutes": row.otp_expiry_minutes,
        "admin_otp_expiry_minutes": row.admin_otp_expiry_minutes,
        "max_otps_per_email_per_hour": row.max_otps_per_email_per_hour,
        "max_otps_per_ip_per_day": row.max_otps_per_ip_per_day,
        "maintenance_mode": row.maintenance_mode,
        "updated_at": row.updated_at.isoformat(),
    }
