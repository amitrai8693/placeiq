import os
import re
import sys
from datetime import datetime, timedelta, timezone
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.config import Settings  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.core.errors import AppError  # noqa: E402
from app.core.security import (  # noqa: E402
    ensure_password_not_reused,
    hash_password,
    normalize_and_validate_gmail,
    record_password_history,
    validate_password_policy,
)
from app.models.platform import AuditLog  # noqa: E402
from app.models.user import OtpCode, PasswordHistory, User  # noqa: E402
from app.services.email_service import (  # noqa: E402
    ConsoleEmailProvider,
    EmailProvider,
    build_admin_login_alert_template,
    build_invite_email_template,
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
            password_hash=hash_password("Valkyrie$99Grid!"),
            role="STUDENT",
            status="ACTIVE",
            is_active=True,
        )
        admin = User(
            name="Root Admin",
            email="root.admin@gmail.com",
            password_hash=hash_password("Orbital#Shield$88"),
            role="ADMIN",
            status="ACTIVE",
            is_active=True,
        )
        db.add_all([user, admin])
        db.commit()
        db.refresh(user)
        db.refresh(admin)
        yield db, user, admin, LocalSession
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
            raise RuntimeError("Transient API failure")
        self.sent.append(
            {
                "to_email": to_email,
                "subject": subject,
                "html_body": html_body,
                "text_body": text_body,
            }
        )


def test_gmail_only_validation_and_masking():
    assert normalize_and_validate_gmail("  Amit.Rai@Gmail.COM ") == "amit.rai@gmail.com"
    for bad in ("user@yahoo.com", "user@outlook.com", "user@college.edu", "not-an-email"):
        with pytest.raises(AppError):
            normalize_and_validate_gmail(bad)
    assert mask_email("amit.rai@gmail.com") == "a***@gmail.com"


def test_password_policy_every_rule_and_last_2_history(unit_db):
    # Valid 8-char (no special char required) and 64-char passwords pass
    validate_password_policy("Alpha123", role="STUDENT", email="aarav@gmail.com")
    validate_password_policy("A" + "b" * 62 + "9", role="ADMIN", email="rootadm@gmail.com")

    # Min 8 & max 64 length checks
    with pytest.raises(AppError):
        validate_password_policy("Short1A", role="STUDENT")  # 7 chars
    with pytest.raises(AppError):
        validate_password_policy("A" + "b" * 63 + "9", role="STUDENT")  # 65 chars

    # Missing upper, lower, digit, or containing space
    for bad in (
        "lowercase99",
        "UPPERCASE99",
        "NoDigitsHereAb",
        "Has Space99Ab",
    ):
        with pytest.raises(AppError):
            validate_password_policy(bad, role="STUDENT")

    # Must not contain email address or email username
    with pytest.raises(AppError):
        validate_password_policy("Myxuser99Ab", role="STUDENT", email="xuser99@gmail.com")
    with pytest.raises(AppError):
        validate_password_policy("A1xuser99@gmail.com", role="STUDENT", email="xuser99@gmail.com")

    # Password history: keep latest 2 bcrypt hashes & block reuse of last 2 passwords
    db, user, _admin, _ls = unit_db
    p1 = "Valkyrie$99Grid!"  # existing password_hash created in fixture (no history row yet)
    with pytest.raises(AppError) as reuse_existing:
        ensure_password_not_reused(db, user, p1)
    assert reuse_existing.value.message == "You cannot reuse your last 2 passwords. Please choose a different password."

    p2 = "SecondPass88"
    h2 = hash_password(p2)
    record_password_history(db, user, h2)
    user.password_hash = h2
    db.commit()

    # Now both p1 and p2 are blocked (2 rows stored)
    assert db.query(PasswordHistory).filter(PasswordHistory.user_id == user.id).count() == 2
    for prev_pw in (p1, p2):
        with pytest.raises(AppError) as err:
            ensure_password_not_reused(db, user, prev_pw)
        assert err.value.message == "You cannot reuse your last 2 passwords. Please choose a different password."

    # Update to p3 -> only [p3, p2] remain, so p1 becomes allowed again
    p3 = "ThirdPass99"
    h3 = hash_password(p3)
    record_password_history(db, user, h3)
    user.password_hash = h3
    db.commit()

    assert db.query(PasswordHistory).filter(PasswordHistory.user_id == user.id).count() == 2
    ensure_password_not_reused(db, user, p1)  # allowed now
    for blocked_pw in (p2, p3):
        with pytest.raises(AppError):
            ensure_password_not_reused(db, user, blocked_pw)


def test_otp_hmac_generation_and_email_templates(monkeypatch):
    codes = {generate_otp_code() for _ in range(25)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    assert len(codes) > 10

    digest = hash_otp_code(42, "login", "123456")
    assert "123456" not in digest
    assert verify_otp_hash(42, "login", "123456", digest) is True
    assert verify_otp_hash(42, "login", "654321", digest) is False

    with pytest.raises(ValidationError):
        Settings(ENV="production", EMAIL_MODE="console")

    tmpl = build_otp_email_template("654321", "login", expiry_minutes=5, app_name="PlaceIQ")
    assert tmpl.subject == "Your login code"
    assert "654321" in tmpl.html_body and "<a " not in tmpl.html_body.lower()
    assert build_otp_email_template("111222", "reset_password", 5).subject == "Reset your password"
    assert build_invite_email_template("http://localhost:5173/accept-invite?token=abc", "TPO").subject == "You are invited as TPO"
    assert build_admin_login_alert_template("2026-12-05", "1.2.3.4", "Chrome").subject == "New admin login"

    prod_settings = Settings(ENV="production", EMAIL_MODE="resend")
    monkeypatch.setattr("app.services.email_service.get_settings", lambda: prod_settings)
    with pytest.raises(RuntimeError):
        ConsoleEmailProvider().send("user@gmail.com", "Test", "<p>x</p>", "x")


def test_email_retries_and_admin_3min_3attempt_otp(unit_db):
    db, user, admin, LocalSession = unit_db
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
    assert ok is True and provider.calls == 3

    # Admin OTP expires in 3 minutes and locks Admin account for 30 minutes after 3 wrong attempts
    set_email_provider_override(CaptureEmailProvider())
    adm_otp, adm_exp_sec = create_and_send_otp(
        db=db,
        user=admin,
        purpose="login",
        to_email=admin.email,
        ip_address="10.0.0.9",
        enforce_cooldown=False,
    )
    assert adm_exp_sec == 180
    assert adm_otp.max_attempts == 3

    for _ in range(3):
        with pytest.raises(AppError):
            verify_otp_by_session(db, adm_otp.session_id, "login", "000001")

    db.refresh(admin)
    assert admin.status == "LOCKED"
    assert admin.locked_until is not None


def test_otp_lifecycle_expiry_single_use_cooldown_invalidation_and_cleanup(unit_db):
    db, user, _admin, _LocalSession = unit_db
    mock_prov = CaptureEmailProvider()
    set_email_provider_override(mock_prov)

    otp1, _ = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.1", enforce_cooldown=False)
    code1 = re.search(r"\b(\d{6})\b", mock_prov.sent[0]["text_body"]).group(1)

    row1 = db.query(OtpCode).filter(OtpCode.id == otp1.id).first()
    assert code1 not in row1.code_hash

    with pytest.raises(AppError) as cool:
        create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.1", enforce_cooldown=True)
    assert cool.value.status_code == 429

    row1.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
    db.commit()
    otp2, _ = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.1", enforce_cooldown=True)
    db.expire_all()
    assert db.query(OtpCode).filter(OtpCode.id == otp1.id).first().consumed_at is not None

    with pytest.raises(AppError):
        verify_otp_by_session(db, otp1.session_id, "login", code1)

    code2 = re.search(r"\b(\d{6})\b", mock_prov.sent[1]["text_body"]).group(1)
    wrong = "000000" if code2 != "000000" else "999999"
    for _ in range(5):
        with pytest.raises(AppError):
            verify_otp_by_session(db, otp2.session_id, "login", wrong)
    with pytest.raises(AppError) as lock_err:
        verify_otp_by_session(db, otp2.session_id, "login", code2)
    assert lock_err.value.code == "OTP_LOCKED"
    assert db.query(AuditLog).filter(AuditLog.action == "OTP_LOCKED").count() == 1

    # Expired OTP rejected; valid OTP single-use; cleanup removes old rows (>24h)
    db.query(OtpCode).delete()
    db.commit()
    otp3, _ = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.2", enforce_cooldown=False)
    code3 = re.search(r"\b(\d{6})\b", mock_prov.sent[2]["text_body"]).group(1)
    otp3.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    with pytest.raises(AppError) as exp_err:
        verify_otp_by_session(db, otp3.session_id, "login", code3)
    assert exp_err.value.code == "OTP_EXPIRED"

    otp4, _ = create_and_send_otp(db, user, "login", user.email, ip_address="10.0.0.2", enforce_cooldown=False)
    code4 = re.search(r"\b(\d{6})\b", mock_prov.sent[3]["text_body"]).group(1)
    verify_otp_by_session(db, otp4.session_id, "login", code4)
    with pytest.raises(AppError):
        verify_otp_by_session(db, otp4.session_id, "login", code4)

    db.query(OtpCode).filter(OtpCode.id == otp3.id).first().created_at = datetime.now(timezone.utc) - timedelta(hours=25)
    db.commit()
    assert cleanup_old_otps(db) == 1
    assert db.query(OtpCode).filter(OtpCode.id == otp4.id).first() is not None
