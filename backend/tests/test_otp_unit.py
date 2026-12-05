import os
import re
import sys
from datetime import datetime, timedelta, timezone
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.config import Settings  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.core.errors import AppError  # noqa: E402
from app.core.security import hash_password, validate_password_strength  # noqa: E402
from app.models.platform import AuditLog, EmailLog  # noqa: E402
from app.models.user import OtpCode, User  # noqa: E402
from app.services.email_service import (  # noqa: E402
    ConsoleEmailProvider,
    EmailProvider,
    build_otp_email_template,
    create_email_log_entry,
    deliver_email_with_retries,
    mask_email,
    set_email_provider_override,
)
from app.services.otp_service import (  # noqa: E402
    cleanup_old_otps,
    create_and_send_otp,
    generate_otp_code,
    hash_otp_code,
    verify_otp_by_session,
    verify_otp_hash,
)


@pytest.fixture()
def unit_db(tmp_path):
    db_file = tmp_path / "otp_unit.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = LocalSession()
    try:
        user = User(
            name="Unit Tester",
            email="amit.rai@gmail.com",
            password_hash=hash_password("StrongPass123"),
            role="student",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        yield db, user, LocalSession
    finally:
        db.close()
        eng.dispose()
        set_email_provider_override(None)


class CaptureEmailProvider(EmailProvider):
    name = "mock"

    def __init__(self, fail_times: int = 0):
        self.fail_times = fail_times
        self.calls = 0
        self.sent = []

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("Transient SMTP failure")
        self.sent.append(
            {
                "to_email": to_email,
                "subject": subject,
                "html_body": html_body,
                "text_body": text_body,
            }
        )


def test_otp_generation_hmac_hashing_and_masking():
    codes = {generate_otp_code() for _ in range(25)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    assert len(codes) > 10

    digest = hash_otp_code(42, "login", "123456")
    assert "123456" not in digest
    assert verify_otp_hash(42, "login", "123456", digest) is True
    assert verify_otp_hash(42, "login", "654321", digest) is False
    assert verify_otp_hash(42, "reset_password", "123456", digest) is False
    assert mask_email("amit.rai@gmail.com") == "a***@gmail.com"


def test_password_strength_rules():
    validate_password_strength("StrongPass99")
    for bad in ("Short1A", "alllowercase1", "ALLUPPERCASE1", "NoDigitsHere", "Password123"):
        with pytest.raises(AppError):
            validate_password_strength(bad)


def test_console_email_blocked_in_production_and_template_rendering(monkeypatch):
    with pytest.raises(ValidationError):
        Settings(ENV="production", EMAIL_MODE="console")

    tmpl = build_otp_email_template("654321", "login", expiry_minutes=5, app_name="PlaceIQ")
    assert tmpl.subject == "Your login code"
    assert "654321" in tmpl.html_body and "654321" in tmpl.text_body
    assert "5 minutes" in tmpl.html_body
    assert "If this wasn't you, ignore this email and change your password." in tmpl.html_body
    assert "<a " not in tmpl.html_body.lower()

    reset_tmpl = build_otp_email_template("111222", "reset_password", expiry_minutes=5)
    assert reset_tmpl.subject == "Reset your password"

    # ConsoleEmailProvider must refuse to execute under production settings
    prod_settings = Settings(ENVIRONMENT="production", EMAIL_MODE="smtp")
    monkeypatch.setattr("app.services.email_service.get_settings", lambda: prod_settings)
    with pytest.raises(RuntimeError):
        ConsoleEmailProvider().send("user@example.com", "Test", "<p>x</p>", "x")


def test_email_delivery_retries_three_times_and_tracks_status(unit_db):
    db, user, LocalSession = unit_db
    provider = CaptureEmailProvider(fail_times=2)
    entry = create_email_log_entry(db, user.email, "Your login code", "login")
    db.commit()

    ok = deliver_email_with_retries(
        entry.id,
        user.email,
        "Your login code",
        "<p>Code 123456</p>",
        "Code 123456",
        provider=provider,
        session_factory=LocalSession,
        backoff_seconds=(0.0, 0.0),
    )
    assert ok is True
    assert provider.calls == 3
    db.expire_all()
    refreshed = db.query(EmailLog).filter(EmailLog.id == entry.id).first()
    assert refreshed.delivery_status == "sent"
    assert refreshed.attempts == 3
    assert "123456" not in refreshed.body
    assert refreshed.to_email == "a***@gmail.com"


def test_otp_lifecycle_expiry_single_use_attempts_and_invalidation(unit_db):
    db, user, _ = unit_db
    mock_prov = CaptureEmailProvider()
    set_email_provider_override(mock_prov)

    otp1 = create_and_send_otp(
        db=db,
        user=user,
        purpose="login",
        to_email=user.email,
        ip_address="10.0.0.1",
        enforce_cooldown=False,
    )
    assert len(mock_prov.sent) == 1
    code1 = re.search(r"\b(\d{6})\b", mock_prov.sent[0]["text_body"]).group(1)

    # DB stores ONLY HMAC hash, never plain code
    row1 = db.query(OtpCode).filter(OtpCode.id == otp1.id).first()
    assert row1.code_hash != code1
    assert code1 not in row1.code_hash

    # Resend cooldown blocks immediate second OTP within 60 seconds
    with pytest.raises(AppError) as cool_err:
        create_and_send_otp(
            db=db,
            user=user,
            purpose="login",
            to_email=user.email,
            ip_address="10.0.0.1",
            enforce_cooldown=True,
        )
    assert cool_err.value.status_code == 429

    # New OTP created cleanly (when cooldown bypassed/elapsed) invalidates old active OTP
    row1.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
    db.commit()
    otp2 = create_and_send_otp(
        db=db,
        user=user,
        purpose="login",
        to_email=user.email,
        ip_address="10.0.0.1",
        enforce_cooldown=True,
    )
    db.expire_all()
    assert db.query(OtpCode).filter(OtpCode.id == otp1.id).first().consumed_at is not None

    # Old code fails immediately
    with pytest.raises(AppError):
        verify_otp_by_session(db, otp1.session_id, "login", code1)

    # 5 wrong attempts lock OTP2 & log OTP_LOCKED
    code2 = re.search(r"\b(\d{6})\b", mock_prov.sent[1]["text_body"]).group(1)
    wrong = "000000" if code2 != "000000" else "999999"
    for _ in range(5):
        with pytest.raises(AppError):
            verify_otp_by_session(db, otp2.session_id, "login", wrong)

    # Even correct code is now rejected because max_attempts reached
    with pytest.raises(AppError) as lock_err:
        verify_otp_by_session(db, otp2.session_id, "login", code2)
    assert lock_err.value.code == "OTP_LOCKED"
    assert db.query(AuditLog).filter(AuditLog.action == "OTP_LOCKED").count() == 1

    # Fresh OTP3: expired OTP rejected; fresh OTP4 works once (single use)
    db.query(OtpCode).delete()
    db.commit()
    otp3 = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.2", enforce_cooldown=False)
    code3 = re.search(r"\b(\d{6})\b", mock_prov.sent[2]["text_body"]).group(1)
    otp3.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    with pytest.raises(AppError) as exp_err:
        verify_otp_by_session(db, otp3.session_id, "login", code3)
    assert exp_err.value.code == "OTP_EXPIRED"

    otp4 = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.2", enforce_cooldown=False)
    code4 = re.search(r"\b(\d{6})\b", mock_prov.sent[3]["text_body"]).group(1)
    verify_otp_by_session(db, otp4.session_id, "login", code4)
    # Reuse rejected
    with pytest.raises(AppError):
        verify_otp_by_session(db, otp4.session_id, "login", code4)

    # Cleanup deletes expired/consumed rows older than 24h while keeping recent ones
    old_row = db.query(OtpCode).filter(OtpCode.id == otp3.id).first()
    old_row.created_at = datetime.now(timezone.utc) - timedelta(hours=25)
    db.commit()
    deleted = cleanup_old_otps(db)
    assert deleted == 1
    assert db.query(OtpCode).filter(OtpCode.id == otp4.id).first() is not None
