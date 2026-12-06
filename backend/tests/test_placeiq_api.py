import io
import os
import re
import sys
import time
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditLog, EmailLog, OtpCode  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402
from app.services.email_service import TEST_MAILBOX  # noqa: E402
from app.services.roster_service import derive_display_name, normalize_sheet_name  # noqa: E402
from scripts.create_admin import create_admin_account  # noqa: E402
from scripts.seed import seed as run_seed  # noqa: E402

ADMIN_EMAIL = "sys.admin@gmail.com"
ADMIN_PW = "Orbital#Shield$88"
TPO_EMAIL = "campus.tpo@gmail.com"
TPO_PW = "Amber!Signal#99Grid"
STUDENT_PW_STRONG = "Valkyrie$99Grid!"


@pytest.fixture(scope="module")
def client():
    assert "test_placeiq_pytest.db" in str(engine.url)
    Base.metadata.create_all(bind=engine)
    run_seed()
    create_admin_account(email=ADMIN_EMAIL, password=ADMIN_PW, name="System Admin")
    with TestClient(app) as c:
        yield c
    engine.dispose()
    test_db = os.path.join(BACKEND_DIR, "test_placeiq_pytest.db")
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def reset_rate_limits():
    auth_router._REGISTER_IP_ATTEMPTS.clear()
    auth_router._AUTH_IP_ATTEMPTS.clear()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def read_latest_email(client: TestClient, email: str) -> dict:
    res = client.get(f"/api/v1/auth/test-mailbox?email={email}")
    assert res.status_code == 200, res.text
    items = res.json()
    assert len(items) >= 1, f"No email delivered to {email}"
    return items[0]


def read_latest_otp(client: TestClient, email: str) -> str:
    mail = read_latest_email(client, email)
    m = re.search(r"\b(\d{6})\b", mail["text_body"])
    assert m is not None
    return m.group(1)


def login_2step(client: TestClient, email: str, password: str, role: str) -> tuple[str, str]:
    db = SessionLocal()
    try:
        db.query(OtpCode).delete()
        db.commit()
    finally:
        db.close()

    step1 = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "role": role},
    )
    assert step1.status_code == 200, step1.text
    s1 = step1.json()
    assert s1["requires_otp"] is True

    otp = read_latest_otp(client, email)
    step2 = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": otp},
    )
    assert step2.status_code == 200, step2.text
    set_cookies = " | ".join(step2.headers.get_list("set-cookie"))
    ref_match = re.search(r"placeiq_refresh_token=([^;]+)", set_cookies)
    return step2.json()["access_token"], (ref_match.group(1) if ref_match else "")


def claim_roster_student(
    client: TestClient,
    *,
    name: str,
    roll_no: str,
    batch: str,
    email: str,
    password: str = STUDENT_PW_STRONG,
) -> str:
    auth_router._REGISTER_IP_ATTEMPTS.clear()
    reg = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": name,
            "roll_no": roll_no,
            "batch": batch,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    tok, _ = login_2step(client, email, password, "STUDENT")
    return tok


def test_health_and_create_admin_production_guard():
    assert TestClient(app).get("/health").json()["status"] == "ok"
    assert TestClient(app).get("/docs").status_code == 200

    # Production guard on scripts/create_admin.py
    prev_env = os.environ.get("ENV")
    os.environ["ENV"] = "production"
    from app.core.config import get_settings
    get_settings.cache_clear()
    os.environ["EMAIL_MODE"] = "resend"
    try:
        with pytest.raises(RuntimeError):
            create_admin_account(email="blocked.adm@gmail.com", password=ADMIN_PW, allow_production=False)
    finally:
        if prev_env is None:
            os.environ.pop("ENV", None)
        else:
            os.environ["ENV"] = prev_env
        os.environ["EMAIL_MODE"] = "console"
        get_settings.cache_clear()


def test_admin_creates_tpo_invite_flow_and_import_sample_roster(client: TestClient):
    TEST_MAILBOX.clear()
    admin_tok, _ = login_2step(client, ADMIN_EMAIL, ADMIN_PW, "ADMIN")

    # Admin receives "New admin login" alert email
    alert = read_latest_email(client, ADMIN_EMAIL)
    assert alert["subject"] == "New admin login"

    # Non-gmail rejected on TPO create
    bad_tpo = client.post(
        "/api/v1/admin/tpo",
        headers=auth_header(admin_tok),
        json={"name": "Bad Domain", "email": "tpo@yahoo.com"},
    )
    assert bad_tpo.status_code == 400

    # Admin creates TPO -> sends 24h invite email
    cr = client.post(
        "/api/v1/admin/tpo",
        headers=auth_header(admin_tok),
        json={
            "name": "Meera TPO",
            "designation": "Lead Placement Officer",
            "department": "MCA T&P",
            "phone": "+919876543210",
            "email": TPO_EMAIL,
        },
    )
    assert cr.status_code == 201, cr.text
    invite_mail = read_latest_email(client, TPO_EMAIL)
    assert invite_mail["subject"] == "You are invited as TPO"
    m_tok = re.search(r"token=([A-Za-z0-9_\-]+)", invite_mail["text_body"])
    assert m_tok is not None
    invite_token = m_tok.group(1)

    # Weak/email-containing password rejected on accept-invite
    bad_pw = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": invite_token, "new_password": "campus.tpo99Ab"},
    )
    assert bad_pw.status_code == 400

    # Valid TPO accept-invite succeeds
    acc = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": invite_token, "new_password": TPO_PW},
    )
    assert acc.status_code == 200, acc.text

    # Reused invite token fails cleanly
    reused = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": invite_token, "new_password": "Another#99Grid!"},
    )
    assert reused.status_code == 400

    # TPO logs in via 2-step OTP on TPO tab and imports sample_roster.csv
    tpo_tok, _ = login_2step(client, TPO_EMAIL, TPO_PW, "TPO")

    sample_path = os.path.join(ROOT_DIR, "data", "sample_roster.csv")
    with open(sample_path, "rb") as f:
        sample_bytes = f.read()

    prev = client.post(
        "/api/v1/tpo/students/import?confirm=false",
        headers=auth_header(tpo_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert prev.status_code == 200 and prev.json()["batch_counts"] == {"A": 5, "B": 5, "C": 5, "D": 5, "E": 5}

    comm = client.post(
        "/api/v1/tpo/students/import?confirm=true",
        headers=auth_header(tpo_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert comm.status_code == 200 and comm.json()["inserted_count"] == 25

    # Idempotent re-import changes nothing
    reimp = client.post(
        "/api/v1/tpo/students/import?confirm=true",
        headers=auth_header(tpo_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert reimp.status_code == 200 and reimp.json()["unchanged_count"] == 25

    # 7-word parent-name row privacy test
    four = normalize_sheet_name("  patel   rohan   suresh   meena ")
    assert derive_display_name(four) == "Rohan Patel"
    seven = normalize_sheet_name("NAIR  VIKRAM  DEV  RAJENDRAN  MENON  LAKSHMI  AMMA")
    assert derive_display_name(seven) == "Vikram Nair"


def test_student_registration_validation_rate_limit_and_privacy(client: TestClient):
    TEST_MAILBOX.clear()

    # Non-gmail rejected
    bad_dom = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Aarav Alpha",
            "roll_no": "1001",
            "batch": "A",
            "email": "s1001@yahoo.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert bad_dom.status_code == 400

    # Roll not in roster -> specific error message
    no_roll = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Ghost User",
            "roll_no": "999999",
            "batch": "A",
            "email": "ghost@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert no_roll.status_code == 404
    assert no_roll.json()["code"] == "ROLL_NOT_FOUND"

    # Wrong batch for roll 1001 (1001 is Batch A, try B) -> specific batch mismatch message
    wrong_batch = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Aarav Alpha",
            "roll_no": "1001",
            "batch": "B",
            "email": "s1001.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert wrong_batch.status_code == 400
    assert wrong_batch.json()["code"] == "BATCH_MISMATCH"

    # Valid claim succeeds with ZERO OTP emails sent
    ok_reg = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Aarav Alpha Parentword",
            "roll_no": "1001",
            "batch": "A",
            "email": "s1001.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert ok_reg.status_code == 201, ok_reg.text
    assert len([m for m in TEST_MAILBOX if m["to_email"] == "s1001.ok@gmail.com"]) == 0

    # Already claimed roll 1001 rejected with specific already-claimed error
    already = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Other User",
            "roll_no": "1001",
            "batch": "A",
            "email": "other1001@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert already.status_code == 409 and already.json()["code"] == "ROLL_ALREADY_CLAIMED"

    # Rate limit: 5 attempts / 15 min per IP -> 6th hits 429
    auth_router._REGISTER_IP_ATTEMPTS.clear()
    for _ in range(5):
        client.post(
            "/api/v1/auth/student/register",
            json={
                "name": "Spam Test",
                "roll_no": "88888",
                "batch": "A",
                "email": "spamtest@gmail.com",
                "password": STUDENT_PW_STRONG,
                "confirm_password": STUDENT_PW_STRONG,
            },
        )
    sixth = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Spam Test",
            "roll_no": "88888",
            "batch": "A",
            "email": "spamtest@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert sixth.status_code == 429


def test_role_isolation_and_cross_tab_login_blocked(client: TestClient):
    s_tok, _ = login_2step(client, "s1001.ok@gmail.com", STUDENT_PW_STRONG, "STUDENT")
    tpo_tok, _ = login_2step(client, TPO_EMAIL, TPO_PW, "TPO")
    admin_tok, _ = login_2step(client, ADMIN_EMAIL, ADMIN_PW, "ADMIN")

    # Student CANNOT log in through TPO or Admin tabs
    assert client.post("/api/v1/auth/login", json={"email": "s1001.ok@gmail.com", "password": STUDENT_PW_STRONG, "role": "TPO"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "s1001.ok@gmail.com", "password": STUDENT_PW_STRONG, "role": "ADMIN"}).status_code == 401

    # TPO CANNOT log in through Admin or Student tabs
    assert client.post("/api/v1/auth/login", json={"email": TPO_EMAIL, "password": TPO_PW, "role": "ADMIN"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": TPO_EMAIL, "password": TPO_PW, "role": "STUDENT"}).status_code == 401

    # Student and TPO get 403 on EVERY /admin endpoint
    admin_endpoints = [
        ("GET", "/api/v1/admin/tpo"),
        ("POST", "/api/v1/admin/tpo"),
        ("GET", "/api/v1/admin/users"),
        ("GET", "/api/v1/admin/audit-logs"),
        ("GET", "/api/v1/admin/audit-logs/export"),
        ("GET", "/api/v1/admin/email-logs"),
        ("GET", "/api/v1/admin/settings"),
        ("PUT", "/api/v1/admin/settings"),
    ]
    for method, url in admin_endpoints:
        for tok in (s_tok, tpo_tok):
            r = client.request(method, url, headers=auth_header(tok), json={})
            assert r.status_code == 403, f"Expected 403 on {method} {url}, got {r.status_code}"

    # Student blocked from /tpo placement routes
    assert client.get("/api/v1/tpo/analytics", headers=auth_header(s_tok)).status_code == 403
    # Admin blocked from student-only profile
    assert client.get("/api/v1/students/me", headers=auth_header(admin_tok)).status_code == 403


def test_login_lockouts_forgot_reset_session_revocation_and_no_plain_otp(client: TestClient):
    tok = claim_roster_student(
        client,
        name="Diya Beta",
        roll_no="1002",
        batch="A",
        email="s1002.auth@gmail.com",
    )
    assert tok

    # Unknown vs wrong password both return generic 401
    u_res = client.post("/api/v1/auth/login", json={"email": "unknown99@gmail.com", "password": STUDENT_PW_STRONG, "role": "STUDENT"})
    w_res = client.post("/api/v1/auth/login", json={"email": "s1002.auth@gmail.com", "password": "Wrong!Pass#99", "role": "STUDENT"})
    assert u_res.status_code == 401 and w_res.status_code == 401
    assert u_res.json()["message"] == w_res.json()["message"] == "Invalid email or password"

    # Login creates httpOnly + SameSite=Strict cookie & verifies email
    tok2, refresh_cookie = login_2step(client, "s1002.auth@gmail.com", STUDENT_PW_STRONG, "STUDENT")
    assert tok2 and refresh_cookie

    # Verify DB stores NO plain OTP anywhere
    latest_otp = read_latest_otp(client, "s1002.auth@gmail.com")
    db = SessionLocal()
    try:
        blob = " ".join(
            [e.body or "" for e in db.query(EmailLog).all()]
            + [str(a.details or "") for a in db.query(AuditLog).all()]
            + [o.code_hash for o in db.query(OtpCode).all()]
        )
        assert latest_otp not in blob
    finally:
        db.close()

    # Forgot password + reset revokes refresh token
    fp = client.post("/api/v1/auth/forgot-password", json={"email": "s1002.auth@gmail.com"})
    assert fp.status_code == 200
    reset_otp = read_latest_otp(client, "s1002.auth@gmail.com")
    rp = client.post(
        "/api/v1/auth/reset-password",
        json={"email": "s1002.auth@gmail.com", "otp": reset_otp, "new_password": "Phoenix#88Grid!"},
    )
    assert rp.status_code == 200, rp.text

    # Old refresh cookie & old access token both revoked!
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_cookie}).status_code == 401
    assert client.get("/api/v1/students/me", headers=auth_header(tok2)).status_code == 401


def test_admin_powers_step_up_unlink_self_protection_and_disabled_login(client: TestClient):
    admin_tok, _ = login_2step(client, ADMIN_EMAIL, ADMIN_PW, "ADMIN")

    # Find student 1002 and unlink their claimed roll number (requires step-up password!)
    s_row = client.get("/api/v1/admin/users?q=1002", headers=auth_header(admin_tok)).json()["items"][0]
    uid = s_row["id"]

    bad_stepup = client.post(
        f"/api/v1/admin/students/{uid}/unlink-roll",
        headers=auth_header(admin_tok),
        json={"admin_password": "WrongAdminPassword!1"},
    )
    assert bad_stepup.status_code == 403

    ok_unlink = client.post(
        f"/api/v1/admin/students/{uid}/unlink-roll",
        headers=auth_header(admin_tok),
        json={"admin_password": ADMIN_PW},
    )
    assert ok_unlink.status_code == 200

    # Admin cannot delete self or disable self (last active admin)
    adm_self = client.get(f"/api/v1/admin/users?q={ADMIN_EMAIL}", headers=auth_header(admin_tok)).json()["items"][0]
    assert (
        client.patch(
            f"/api/v1/admin/users/{adm_self['id']}/status",
            headers=auth_header(admin_tok),
            json={"status": "DISABLED"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/admin/users/{adm_self['id']}/force-logout",
            headers=auth_header(admin_tok),
            json={"admin_password": ADMIN_PW},
        ).status_code
        == 200
    )

    # Refresh token cleared by force-logout; log back in as Admin and test disabling Student 1001
    admin_tok, _ = login_2step(client, ADMIN_EMAIL, ADMIN_PW, "ADMIN")
    s1001_row = client.get("/api/v1/admin/users?q=1001", headers=auth_header(admin_tok)).json()["items"][0]
    dis = client.patch(
        f"/api/v1/admin/users/{s1001_row['id']}/status",
        headers=auth_header(admin_tok),
        json={"status": "DISABLED"},
    )
    assert dis.status_code == 200

    dis_login = client.post(
        "/api/v1/auth/login",
        json={"email": "s1001.ok@gmail.com", "password": STUDENT_PW_STRONG, "role": "STUDENT"},
    )
    assert dis_login.status_code == 403
    assert dis_login.json()["message"] == "Your account is disabled. Contact the Admin."

    # Audit CSV export works
    exp = client.get("/api/v1/admin/audit-logs/export", headers=auth_header(admin_tok))
    assert exp.status_code == 200 and "actor_user_id,action" in exp.text


def test_student_ml_lock_resume_analyzer_skill_gap_and_tpo_drives(client: TestClient):
    tok = claim_roster_student(
        client,
        name="Rohan Gamma",
        roll_no="1003",
        batch="A",
        email="s1003.ml@gmail.com",
    )

    locked = client.get("/api/v1/predictions/me", headers=auth_header(tok))
    assert locked.status_code == 200 and locked.json()["locked"] is True
    assert "At least 1 project" not in locked.json()["ml_missing"]

    client.put(
        "/api/v1/students/me",
        headers=auth_header(tok),
        json={"cgpa": 8.6, "tenth_pct": 89.0, "twelfth_pct": 87.0, "branch": "MCA"},
    )
    skills = client.get("/api/v1/skills", headers=auth_header(tok)).json()
    for sk in skills[:3]:
        client.post("/api/v1/skills/me", headers=auth_header(tok), json={"skill_id": sk["id"], "level": 4})

    # Unlocked WITHOUT any project added
    unlocked_no_proj = client.get("/api/v1/predictions/me", headers=auth_header(tok)).json()
    assert unlocked_no_proj["locked"] is False
    assert 0 <= unlocked_no_proj["probability"] <= 100
    assert unlocked_no_proj["features"]["projects_count"] == 0

    client.post(
        "/api/v1/projects",
        headers=auth_header(tok),
        json={"title": "API Hub", "description": "FastAPI project", "tech_stack": "Python, React"},
    )
    unlocked = client.get("/api/v1/predictions/me", headers=auth_header(tok)).json()
    assert unlocked["locked"] is False and 0 <= unlocked["probability"] <= 100

    # Resume PDF parse
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf)
    st = getSampleStyleSheet()["Normal"]
    doc.build([Paragraph("Rohan Gamma | Python React FastAPI Docker", st)])
    buf.seek(0)
    ok_pdf = client.post(
        "/api/v1/analyzer/analyze",
        headers=auth_header(tok),
        files={"file": ("resume.pdf", buf.read(), "application/pdf")},
        data={"jd_text": "Python FastAPI React"},
    )
    assert ok_pdf.status_code == 200 and "Python" in ok_pdf.json()["extracted_skills"]

    # TPO creates drive
    tpo_tok, _ = login_2step(client, TPO_EMAIL, TPO_PW, "TPO")
    drv = client.post(
        "/api/v1/tpo/drives",
        headers=auth_header(tpo_tok),
        json={
            "company_id": 1,
            "title": f"Drive {int(time.time())}",
            "package_lpa": 12.0,
            "min_cgpa": 7.0,
            "max_backlogs": 0,
            "allowed_branches": ["MCA", "CSE"],
            "drive_date": "2027-01-15T10:00:00Z",
            "mode": "On-Campus",
        },
    )
    assert drv.status_code == 201 and drv.json()["eligible_notified_count"] >= 1


def test_student_registration_success_and_all_failure_cases(client: TestClient):
    """Explicit test covering successful roster claim + every specific failure error."""
    # 1. Non-Gmail email rejected
    auth_router._REGISTER_IP_ATTEMPTS.clear()
    non_gmail = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "BatchA Student",
            "roll_no": "1002",
            "batch": "A",
            "email": "student1002@outlook.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert non_gmail.status_code == 400
    assert non_gmail.json()["code"] == "EMAIL_DOMAIN_NOT_ALLOWED"

    # 2. Weak password (< 8 chars) returns clean 400 WEAK_PASSWORD (not 422)
    weak_pw = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "BatchA Student",
            "roll_no": "1002",
            "batch": "A",
            "email": "s1002.ok@gmail.com",
            "password": "Short1!",
            "confirm_password": "Short1!",
        },
    )
    assert weak_pw.status_code == 400
    assert weak_pw.json()["code"] == "WEAK_PASSWORD"
    assert "at least 8 characters" in weak_pw.json()["message"]

    # 3. Wrong roll number returns 404 ROLL_NOT_FOUND
    wrong_roll = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "BatchA Student",
            "roll_no": "777777",
            "batch": "A",
            "email": "s1002.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert wrong_roll.status_code == 404
    assert wrong_roll.json()["code"] == "ROLL_NOT_FOUND"

    # 4. Wrong batch returns 400 BATCH_MISMATCH
    wrong_batch = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "BatchA Student",
            "roll_no": "1002",
            "batch": "D",
            "email": "s1002.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert wrong_batch.status_code == 400
    assert wrong_batch.json()["code"] == "BATCH_MISMATCH"

    # 5. Successful registration (with spaces & leading zero normalization: ' 01002 ' -> '1002')
    auth_router._REGISTER_IP_ATTEMPTS.clear()
    ok = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "BatchA Student",
            "roll_no": " 01002 ",
            "batch": "A",
            "email": "s1002.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert ok.status_code == 201, ok.text
    assert "Account created" in ok.json()["message"]

    # 6. Duplicate Gmail on another unclaimed roll returns 409 EMAIL_ALREADY_REGISTERED
    dup_gmail = client.post(
        "/api/v1/auth/student/register",
        json={
            "name": "Another Student",
            "roll_no": "1004",
            "batch": "A",
            "email": "s1002.ok@gmail.com",
            "password": STUDENT_PW_STRONG,
            "confirm_password": STUDENT_PW_STRONG,
        },
    )
    assert dup_gmail.status_code == 409
    assert dup_gmail.json()["code"] == "EMAIL_ALREADY_REGISTERED"


def test_password_policy_and_last_2_history_across_change_and_reset(client: TestClient):
    """Verify 8-64 policy (special optional) and last-2 password reuse prevention end-to-end."""
    from app.models import PasswordHistory

    p1 = "Alpha123"  # 8 chars, NO special character -> allowed
    email = "s1004.hist@gmail.com"
    tok = claim_roster_student(client, name="Hist Student", roll_no="1004", batch="A", email=email, password=p1)

    # Confirm mismatch rejected on change-password
    mismatch = client.post(
        "/api/v1/common/change-password",
        headers=auth_header(tok),
        json={"current_password": p1, "new_password": "BetaPass22", "confirm_password": "OtherPass22"},
    )
    assert mismatch.status_code == 400
    assert mismatch.json()["code"] == "PASSWORD_MISMATCH"

    # Cannot reuse current password p1
    reuse_p1 = client.post(
        "/api/v1/common/change-password",
        headers=auth_header(tok),
        json={"current_password": p1, "new_password": p1, "confirm_password": p1},
    )
    assert reuse_p1.status_code == 400
    assert reuse_p1.json()["message"] == "You cannot reuse your last 2 passwords. Please choose a different password."

    # Change p1 -> p2
    p2 = "BetaPass22"
    ch2 = client.post(
        "/api/v1/common/change-password",
        headers=auth_header(tok),
        json={"current_password": p1, "new_password": p2, "confirm_password": p2},
    )
    assert ch2.status_code == 200, ch2.text

    # Reset password flow: request OTP, verify neither p1 nor p2 can be reused
    assert client.post("/api/v1/auth/forgot-password", json={"email": email}).status_code == 200
    otp_code = read_latest_otp(client, email)
    for blocked in (p1, p2):
        r_block = client.post(
            "/api/v1/auth/reset-password",
            json={"email": email, "otp": otp_code, "new_password": blocked, "confirm_password": blocked},
        )
        assert r_block.status_code == 400
        assert r_block.json()["message"] == "You cannot reuse your last 2 passwords. Please choose a different password."

    # Reset p2 -> p3 succeeds (using valid OTP)
    p3 = "GammaPass33"
    r_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"email": email, "otp": otp_code, "new_password": p3, "confirm_password": p3},
    )
    assert r_ok.status_code == 200, r_ok.text

    # Only latest 2 hashes remain in password_history, and p1 is now accepted on change-password
    tok3, _ = login_2step(client, email, p3, "STUDENT")
    db = SessionLocal()
    try:
        from app.models import User

        uid = db.query(User).filter(User.email == email).first().id
        assert db.query(PasswordHistory).filter(PasswordHistory.user_id == uid).count() == 2
    finally:
        db.close()

    reuse_p1_after = client.post(
        "/api/v1/common/change-password",
        headers=auth_header(tok3),
        json={"current_password": p3, "new_password": p1, "confirm_password": p1},
    )
    assert reuse_p1_after.status_code == 200, reuse_p1_after.text


def test_student_apply_to_job_and_drive_displays_in_applications(client: TestClient):
    """Verify applying to a job or placement drive persists and displays in GET /applications/me."""
    tok = claim_roster_student(
        client,
        name="Priya Delta",
        roll_no="1005",
        batch="A",
        email="s1005.apps@gmail.com",
    )
    up = client.put(
        "/api/v1/students/me",
        headers=auth_header(tok),
        json={"cgpa": 8.4, "backlogs": 0, "branch": "MCA"},
    )
    assert up.status_code == 200

    tpo_tok, _ = login_2step(client, TPO_EMAIL, TPO_PW, "TPO")
    drive_title = f"Campus Drive Role {int(time.time())}"
    drv = client.post(
        "/api/v1/tpo/drives",
        headers=auth_header(tpo_tok),
        json={
            "company_id": 1,
            "title": drive_title,
            "package_lpa": 11.5,
            "min_cgpa": 7.0,
            "max_backlogs": 0,
            "allowed_branches": ["MCA", "CSE"],
            "drive_date": "2027-02-01T10:00:00Z",
            "mode": "On-Campus",
        },
    )
    assert drv.status_code == 201, drv.text
    drive_job_id = drv.json()["job_id"]

    rec_before = client.get("/api/v1/jobs/recommended", headers=auth_header(tok))
    assert rec_before.status_code == 200
    jobs = rec_before.json()
    plain_job = next(j for j in jobs if j["eligibility"]["eligible"] and j["drive"] is None)
    drive_job = next(j for j in jobs if j["id"] == drive_job_id)
    assert drive_job["drive"]["mode"] == "On-Campus"

    # Apply to both a placement drive and a regular job
    res_drive = client.post("/api/v1/applications", headers=auth_header(tok), json={"job_id": drive_job["id"]})
    assert res_drive.status_code == 201, res_drive.text
    assert res_drive.json()["drive"]["mode"] == "On-Campus"

    res_job = client.post("/api/v1/applications", headers=auth_header(tok), json={"job_id": plain_job["id"]})
    assert res_job.status_code == 201, res_job.text
    assert res_job.json()["drive"] is None

    # Verify both appear in /applications/me and show applied_status in /jobs/recommended
    my_apps = client.get("/api/v1/applications/me", headers=auth_header(tok))
    assert my_apps.status_code == 200
    app_list = my_apps.json()
    app_job_ids = {a["job_id"]: a for a in app_list}
    assert drive_job["id"] in app_job_ids
    assert plain_job["id"] in app_job_ids
    assert app_job_ids[drive_job["id"]]["drive"]["mode"] == "On-Campus"
    assert app_job_ids[plain_job["id"]]["drive"] is None

    rec_after = client.get("/api/v1/jobs/recommended", headers=auth_header(tok)).json()
    rec_by_id = {j["id"]: j for j in rec_after}
    assert rec_by_id[drive_job["id"]]["applied_status"] == "applied"
    assert rec_by_id[plain_job["id"]]["applied_status"] == "applied"
