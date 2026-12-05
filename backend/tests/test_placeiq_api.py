import io
import os
import re
import sys
import time
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
TEST_DB_PATH = os.path.join(BACKEND_DIR, "test_placeiq_pytest.db")

if os.path.exists(TEST_DB_PATH):
    os.remove(TEST_DB_PATH)

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "false"

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
os.chdir(BACKEND_DIR)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditLog, EmailLog, ImportHistory, Notification, OtpCode, Student, User  # noqa: E402
from app.routers import activation as activation_router  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402
from app.services.email_service import TEST_MAILBOX  # noqa: E402
from app.services.roster_service import derive_display_name, normalize_sheet_name  # noqa: E402
from scripts.seed import seed as run_seed  # noqa: E402


@pytest.fixture(scope="module")
def client():
    assert "test_placeiq_pytest.db" in str(engine.url)
    Base.metadata.create_all(bind=engine)
    run_seed()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_activation_rate_limits():
    activation_router._IP_ATTEMPTS.clear()
    activation_router._ROLL_ATTEMPTS.clear()
    auth_router._AUTH_IP_ATTEMPTS.clear()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def read_latest_otp_from_mailbox(client: TestClient, email: str) -> str:
    res = client.get(f"/api/v1/auth/test-mailbox?email={email}")
    assert res.status_code == 200, res.text
    items = res.json()
    assert len(items) >= 1, f"No email found in test mailbox for {email}"
    m = re.search(r"\b(\d{6})\b", items[0]["text_body"])
    assert m is not None
    return m.group(1)


def login_as(client: TestClient, identifier: str, password: str) -> str:
    # Keep feature tests from tripping the 5/hour/email limit across repeated logins
    db = SessionLocal()
    try:
        db.query(OtpCode).delete()
        db.commit()
    finally:
        db.close()

    payload = {"password": password}
    target_email = identifier
    if "@" in identifier:
        payload["email"] = identifier
    else:
        payload["roll_no"] = identifier
        db = SessionLocal()
        try:
            st = db.query(Student).filter(Student.roll_no == identifier).first()
            if st:
                usr = db.query(User).filter(User.id == st.user_id).first()
                if usr and usr.email:
                    target_email = usr.email
        finally:
            db.close()

    step1 = client.post("/api/v1/auth/login", json=payload)
    assert step1.status_code == 200, step1.text
    s1 = step1.json()
    if not s1.get("requires_otp", True):
        return s1["access_token"]

    otp = read_latest_otp_from_mailbox(client, target_email)
    step2 = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": otp},
    )
    assert step2.status_code == 200, step2.text
    return step2.json()["access_token"]


def activate_student_via_otp(client: TestClient, roll_no: str, email: str, password: str = "Student@123", phone: str = "+919876500001") -> str:
    activation_router._IP_ATTEMPTS.clear()
    activation_router._ROLL_ATTEMPTS.clear()

    lk = client.post("/api/v1/activate/lookup", json={"roll_no": roll_no})
    assert lk.status_code == 200, lk.text

    otp_res = client.post(
        "/api/v1/activate/send-otp",
        json={"roll_no": roll_no, "method": "email_otp", "college_email": email},
    )
    assert otp_res.status_code == 200, otp_res.text
    otp_data = otp_res.json()
    code = read_latest_otp_from_mailbox(client, email)

    comp = client.post(
        "/api/v1/activate/complete",
        json={
            "roll_no": roll_no,
            "password": password,
            "email": email,
            "phone": phone,
            "otp_session_id": otp_data["otp_session_id"],
            "otp": code,
        },
    )
    assert comp.status_code == 200, comp.text
    return comp.json()["access_token"]


def test_health_and_openapi(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert client.get("/docs").status_code == 200


def test_seed_demo_data_gating_keeps_students_empty(client: TestClient):
    db = SessionLocal()
    try:
        assert db.query(Student).count() == 0
        assert db.query(User).filter(User.email == "tpo@placeiq.edu").first() is not None
    finally:
        db.close()


def test_display_name_derivation_4_and_7_words():
    four = normalize_sheet_name("  patel   rohan   suresh   meena ")
    assert four == "Patel Rohan Suresh Meena"
    assert derive_display_name(four) == "Rohan Patel"

    seven = normalize_sheet_name("NAIR  VIKRAM  DEV  RAJENDRAN  MENON  LAKSHMI  AMMA")
    assert derive_display_name(seven) == "Vikram Nair"


def test_roster_validation_preview_commit_and_idempotency(client: TestClient):
    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")

    # 1. Invalid columns rejected
    bad_cols = client.post(
        "/api/v1/admin/students/import?confirm=false",
        headers=auth_header(admin_tok),
        files={"file": ("bad_cols.csv", b"id,fullname,division\n1,Test User,A\n", "text/csv")},
    )
    assert bad_cols.status_code == 200
    assert bad_cols.json()["invalid_count"] >= 1

    # 2. Invalid batch, duplicate roll_no, empty name rejected while valid normalized row previews cleanly
    mixed_csv = (
        "roll_no,name_on_sheet,batch\n"
        "9001,  sharma   aarav   ramesh   sunita ,a\n"
        "9001,Dup Roll User Father Mother,b\n"
        "9002,Invalid Batch User Father Mother,Z\n"
        "9003,   ,C\n"
        "abc,Non Int Roll Father Mother,D\n"
    ).encode("utf-8")
    prev_mixed = client.post(
        "/api/v1/admin/students/import?confirm=false",
        headers=auth_header(admin_tok),
        files={"file": ("mixed.csv", mixed_csv, "text/csv")},
    )
    assert prev_mixed.status_code == 200, prev_mixed.text
    pm = prev_mixed.json()
    assert pm["invalid_count"] == 4
    assert pm["batch_counts"]["A"] == 1
    assert pm["new_count"] == 1

    # 3. Preview and commit /data/sample_roster.csv (25 fake students, 5 per batch A-E, includes 7-word row)
    sample_path = os.path.join(ROOT_DIR, "data", "sample_roster.csv")
    with open(sample_path, "rb") as f:
        sample_bytes = f.read()

    prev = client.post(
        "/api/v1/admin/students/import?confirm=false",
        headers=auth_header(admin_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert prev.status_code == 200, prev.text
    p_data = prev.json()
    assert p_data["dry_run"] is True
    assert p_data["new_count"] == 25
    assert p_data["invalid_count"] == 0
    assert p_data["batch_counts"] == {"A": 5, "B": 5, "C": 5, "D": 5, "E": 5}

    # Verify DB still has 0 students after dry-run preview
    db = SessionLocal()
    try:
        assert db.query(Student).count() == 0
    finally:
        db.close()

    # Commit 1st time
    comm1 = client.post(
        "/api/v1/admin/students/import?confirm=true",
        headers=auth_header(admin_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert comm1.status_code == 200, comm1.text
    c1 = comm1.json()
    assert c1["dry_run"] is False
    assert c1["inserted_count"] == 25
    assert c1["updated_count"] == 0
    assert c1["error_count"] == 0

    # Commit 2nd time (idempotent re-import)
    comm2 = client.post(
        "/api/v1/admin/students/import?confirm=true",
        headers=auth_header(admin_tok),
        files={"file": ("sample_roster.csv", sample_bytes, "text/csv")},
    )
    assert comm2.status_code == 200, comm2.text
    c2 = comm2.json()
    assert c2["inserted_count"] == 0
    assert c2["updated_count"] == 0
    assert c2["unchanged_count"] == 25

    # Commit edge test rows with explicit parent names that MUST NEVER appear in DB
    secret_csv = (
        "roll_no,name_on_sheet,batch\n"
        "9101,Gavaskar Rohan Sunil Anjali,B\n"
        "9102,Subramanian Kavya Natarajan Venkatraman Krishnamurthy Radha Devi,C\n"
    ).encode("utf-8")
    comm_secret = client.post(
        "/api/v1/admin/students/import?confirm=true",
        headers=auth_header(admin_tok),
        files={"file": ("secret_test.csv", secret_csv, "text/csv")},
    )
    assert comm_secret.status_code == 200, comm_secret.text
    assert comm_secret.json()["inserted_count"] == 2


def test_no_parents_names_stored_anywhere_in_db_or_api(client: TestClient):
    forbidden_parent_tokens = [
        "Sunil",
        "Anjali",
        "Venkatraman",
        "Krishnamurthy",
        "Radha",
        "Devi",
        "Ramesh",
        "Sunita",
    ]
    db = SessionLocal()
    try:
        s_4 = db.query(Student).filter(Student.roll_no == "9101").first()
        s_7 = db.query(Student).filter(Student.roll_no == "9102").first()
        assert s_4 is not None and s_4.display_name == "Rohan Gavaskar"
        assert s_7 is not None and s_7.display_name == "Kavya Subramanian"

        texts = []
        for u in db.query(User).all():
            texts.extend([u.name or "", u.email or ""])
        for st in db.query(Student).all():
            texts.extend([st.display_name or "", st.about or "", st.roll_no or ""])
        for al in db.query(AuditLog).all():
            texts.extend([al.action or "", str(al.details or "")])
        for ih in db.query(ImportHistory).all():
            texts.append(ih.filename or "")
        for el in db.query(EmailLog).all():
            texts.extend([el.subject or "", el.body or ""])
        for n in db.query(Notification).all():
            texts.extend([n.title or "", n.body or ""])

        corpus = " ".join(texts).lower()
        for tok in forbidden_parent_tokens:
            assert tok.lower() not in corpus, f"Parent token {tok} leaked into DB!"
    finally:
        db.close()


def test_activation_requires_second_factor_tpo_approval_and_rate_limits(client: TestClient):
    # Unclaimed account blocked from login
    unclaimed_login = client.post(
        "/api/v1/auth/login",
        json={"roll_no": "1001", "password": "AnyPassword123"},
    )
    assert unclaimed_login.status_code == 403
    assert unclaimed_login.json()["code"] == "ACCOUNT_NOT_ACTIVATED"

    # Lookup returns batch without leaking full name
    lk = client.post("/api/v1/activate/lookup", json={"roll_no": "1001"})
    assert lk.status_code == 200
    assert lk.json()["batch_division"] == "A"
    assert lk.json()["program"] == "MCA"
    assert "display_name" not in lk.json()

    # Completing activation WITHOUT OTP / approval code MUST fail
    no_2fa = client.post(
        "/api/v1/activate/complete",
        json={"roll_no": "1001", "password": "Student@123", "email": "s1001@college.edu"},
    )
    assert no_2fa.status_code == 400
    assert no_2fa.json()["code"] == "SECOND_FACTOR_REQUIRED"

    # Send OTP and reject bad OTP code (also ensures no plain OTP leaked in response)
    otp_res = client.post(
        "/api/v1/activate/send-otp",
        json={"roll_no": "1001", "method": "email_otp", "college_email": "s1001@college.edu"},
    ).json()
    assert "dev_otp_preview" not in otp_res
    real_otp = read_latest_otp_from_mailbox(client, "s1001@college.edu")
    bad_otp = client.post(
        "/api/v1/activate/complete",
        json={
            "roll_no": "1001",
            "password": "Student@123",
            "email": "s1001@college.edu",
            "otp_session_id": otp_res["otp_session_id"],
            "otp": "000000" if real_otp != "000000" else "999999",
        },
    )
    assert bad_otp.status_code == 400
    assert bad_otp.json()["code"] in ("INVALID_OTP", "SECOND_FACTOR_FAILED")

    # Valid OTP succeeds
    ok = client.post(
        "/api/v1/activate/complete",
        json={
            "roll_no": "1001",
            "password": "Student@123",
            "email": "s1001@college.edu",
            "phone": "+919800001001",
            "otp_session_id": otp_res["otp_session_id"],
            "otp": real_otp,
        },
    )
    assert ok.status_code == 200, ok.text

    # TPO manual approval path for roll_no 1002
    activation_router._IP_ATTEMPTS.clear()
    activation_router._ROLL_ATTEMPTS.clear()
    req_app = client.post(
        "/api/v1/activate/request-approval",
        json={"roll_no": "1002", "email": "s1002@college.edu", "phone": "+919800001002"},
    )
    assert req_app.status_code == 200, req_app.text
    req_id = req_app.json()["request_id"]

    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")
    dec = client.post(
        f"/api/v1/admin/approvals/{req_id}/decide",
        headers=auth_header(admin_tok),
        json={"action": "approve"},
    )
    assert dec.status_code == 200, dec.text
    approval_code = dec.json()["approval_code"]

    ok_tpo = client.post(
        "/api/v1/activate/complete",
        json={
            "roll_no": "1002",
            "password": "Student@123",
            "email": "s1002@college.edu",
            "phone": "+919800001002",
            "approval_code": approval_code,
        },
    )
    assert ok_tpo.status_code == 200, ok_tpo.text

    # Rate limiter: 5 attempts allowed, 6th returns 429
    activation_router._IP_ATTEMPTS.clear()
    activation_router._ROLL_ATTEMPTS.clear()
    for _ in range(5):
        client.post("/api/v1/activate/lookup", json={"roll_no": "1003"})
    sixth = client.post("/api/v1/activate/lookup", json={"roll_no": "1003"})
    assert sixth.status_code == 429
    assert sixth.json()["code"] == "RATE_LIMITED"


def test_rbac_and_student_privacy_isolation(client: TestClient):
    student1_tok = login_as(client, "1001", "Student@123")
    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")
    recruiter_tok = login_as(client, "recruiter1@techcorp.com", "Recruiter@123")

    # Student 1001 can only inspect own profile and edit own display_name
    me = client.get("/api/v1/students/me", headers=auth_header(student1_tok))
    assert me.status_code == 200
    assert me.json()["roll_no"] == "1001"
    assert me.json()["batch_division"] == "A"

    upd = client.put(
        "/api/v1/students/me",
        headers=auth_header(student1_tok),
        json={"display_name": "Aarav K. Sharma"},
    )
    assert upd.status_code == 200
    assert upd.json()["display_name"] == "Aarav K. Sharma"

    # Student blocked from admin, batch endpoints, and recruiter endpoints
    assert client.get("/api/v1/admin/analytics", headers=auth_header(student1_tok)).status_code == 403
    assert client.get("/api/v1/admin/students", headers=auth_header(student1_tok)).status_code == 403
    assert client.get("/api/v1/admin/batches", headers=auth_header(student1_tok)).status_code == 403
    assert client.get("/api/v1/recruiter/jobs", headers=auth_header(student1_tok)).status_code == 403

    # Recruiter blocked from admin & student profile
    assert client.get("/api/v1/admin/drives", headers=auth_header(recruiter_tok)).status_code == 403
    assert client.get("/api/v1/students/me", headers=auth_header(recruiter_tok)).status_code == 403

    # Admin blocked from student-only profile & recruiter-only company
    assert client.get("/api/v1/recruiter/company", headers=auth_header(admin_tok)).status_code == 403
    assert client.get("/api/v1/students/me", headers=auth_header(admin_tok)).status_code == 403


def test_ml_prediction_lock_and_what_if_unlock(client: TestClient):
    tok = activate_student_via_otp(client, "1003", "s1003@college.edu")

    # Initially locked until CGPA, 10th%, 12th%, >=3 skills, >=1 project are filled
    locked_pred = client.get("/api/v1/predictions/me", headers=auth_header(tok))
    assert locked_pred.status_code == 200, locked_pred.text
    lp = locked_pred.json()
    assert lp["locked"] is True
    assert len(lp["ml_missing"]) == 5

    # Fill minimum required fields
    client.put(
        "/api/v1/students/me",
        headers=auth_header(tok),
        json={
            "cgpa": 8.5,
            "tenth_pct": 88.0,
            "twelfth_pct": 86.0,
            "branch": "MCA",
            "target_role": "Full Stack Developer",
            "about": "MCA FY student passionate about Python, React, and backend architecture.",
        },
    )
    skills_catalog = client.get("/api/v1/skills", headers=auth_header(tok)).json()
    assert len(skills_catalog) >= 3
    for sk in skills_catalog[:3]:
        sk_res = client.post(
            "/api/v1/skills/me",
            headers=auth_header(tok),
            json={"skill_id": sk["id"], "level": 4},
        )
        assert sk_res.status_code in (200, 201), sk_res.text

    proj_res = client.post(
        "/api/v1/projects",
        headers=auth_header(tok),
        json={
            "title": "Campus Tracker",
            "description": "Built REST API with FastAPI and React.",
            "tech_stack": "Python, React, FastAPI",
            "impact_metrics": "Served 200 users",
        },
    )
    assert proj_res.status_code == 201, proj_res.text

    # Unlocked prediction succeeds
    pred = client.get("/api/v1/predictions/me", headers=auth_header(tok))
    assert pred.status_code == 200, pred.text
    data = pred.json()
    assert data["locked"] is False
    assert 0 <= data["probability"] <= 100
    assert data["risk_level"] in ("Low", "Medium", "High")

    # What-If simulator: strong profile vs weak profile
    high = client.post(
        "/api/v1/predictions/simulate",
        headers=auth_header(tok),
        json={
            "cgpa": 9.4, "backlogs": 0, "tenth_pct": 92, "twelfth_pct": 91,
            "projects_count": 4, "internships_count": 2, "certifications_count": 3,
            "skills_count": 10, "avg_skill_level": 4.5, "aptitude_avg": 90,
            "coding_avg": 92, "communication_score": 9.0,
        },
    ).json()
    low = client.post(
        "/api/v1/predictions/simulate",
        headers=auth_header(tok),
        json={
            "cgpa": 5.3, "backlogs": 3, "tenth_pct": 62, "twelfth_pct": 60,
            "projects_count": 0, "internships_count": 0, "certifications_count": 0,
            "skills_count": 2, "avg_skill_level": 1.5, "aptitude_avg": 35,
            "coding_avg": 30, "communication_score": 4.0,
        },
    ).json()
    assert high["probability"] > low["probability"]


def test_resume_analyzer_rejects_invalid_type_and_parses_pdf(client: TestClient):
    tok = login_as(client, "1001", "Student@123")
    bad = client.post(
        "/api/v1/analyzer/analyze",
        headers=auth_header(tok),
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad.status_code == 400

    from reportlab.platypus import SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf)
    st = getSampleStyleSheet()["Normal"]
    doc.build([
        Paragraph("Aarav Sharma | s1001@college.edu | https://github.com/aarav", st),
        Paragraph("EDUCATION", st),
        Paragraph("MCA FY CGPA 8.7", st),
        Paragraph("TECHNICAL SKILLS", st),
        Paragraph("Python, React, FastAPI, PostgreSQL, Docker, SQL, Git", st),
        Paragraph("PROJECTS", st),
        Paragraph("- Engineered API reducing latency by 40% for 1000 users.", st),
    ])
    buf.seek(0)
    ok = client.post(
        "/api/v1/analyzer/analyze",
        headers=auth_header(tok),
        files={"file": ("test_resume.pdf", buf.read(), "application/pdf")},
        data={"jd_text": "Looking for Python, FastAPI, React, Docker engineer"},
    )
    assert ok.status_code == 200, ok.text
    res = ok.json()
    assert 0 <= res["ats_score"] <= 100
    assert "Python" in res["extracted_skills"]
    assert res["jd_match"]["score"] > 0


def test_skill_gap_roadmap_and_eligibility_apply(client: TestClient):
    tok = login_as(client, "1003", "Student@123")
    gap = client.get("/api/v1/roles/skill-gap", headers=auth_header(tok))
    assert gap.status_code == 200
    assert len(gap.json()["radar"]) > 0

    rm = client.post("/api/v1/roadmaps/generate", headers=auth_header(tok), json={})
    assert rm.status_code == 200
    rm_data = rm.json()
    first_task = rm_data["plan"][0]["tasks"][0]["id"]
    upd = client.patch(
        f"/api/v1/roadmaps/{rm_data['id']}/tasks",
        headers=auth_header(tok),
        json={"task_id": first_task, "status": "completed"},
    )
    assert upd.status_code == 200
    assert upd.json()["progress"]["completed"] >= 1

    jobs = client.get("/api/v1/jobs/recommended", headers=auth_header(tok)).json()
    ineligible = [j for j in jobs if not j["eligibility"]["eligible"]]
    if ineligible:
        blocked = client.post(
            "/api/v1/applications",
            headers=auth_header(tok),
            json={"job_id": ineligible[0]["id"]},
        )
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "NOT_ELIGIBLE"


def test_admin_batches_export_move_and_drive_creation(client: TestClient):
    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")

    batches = client.get("/api/v1/admin/batches", headers=auth_header(admin_tok))
    assert batches.status_code == 200, batches.text
    b_map = {b["division"]: b for b in batches.json()}
    assert b_map["A"]["total"] >= 5

    b_a = client.get("/api/v1/admin/batches/A", headers=auth_header(admin_tok))
    assert b_a.status_code == 200, b_a.text

    rem = client.post("/api/v1/admin/batches/A/remind", headers=auth_header(admin_tok))
    assert rem.status_code == 200, rem.text

    exp = client.get("/api/v1/admin/students/export-csv?batch=A", headers=auth_header(admin_tok))
    assert exp.status_code == 200, exp.text
    assert "roll_no,display_name,program,year,batch_division,profile_claimed,cgpa,completeness_pct" in exp.text
    assert ",B," not in exp.text

    filtered_analytics = client.get("/api/v1/admin/analytics?batch=A", headers=auth_header(admin_tok))
    assert filtered_analytics.status_code == 200

    # Move roll 1005 to Batch B via admin PATCH and verify updated batch
    s_list = client.get("/api/v1/admin/students?q=1005", headers=auth_header(admin_tok)).json()["items"]
    assert len(s_list) == 1
    s1005_id = s_list[0]["user_id"]
    moved = client.patch(
        f"/api/v1/admin/students/{s1005_id}",
        headers=auth_header(admin_tok),
        json={"batch_division": "B"},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["batch_division"] == "B"

    # Create a new drive for MCA eligible students
    suffix = int(time.time() * 1000) % 100000
    drv = client.post(
        "/api/v1/admin/drives",
        headers=auth_header(admin_tok),
        json={
            "company_id": 1,
            "title": f"Pytest MCA Drive {suffix}",
            "package_lpa": 11.0,
            "min_cgpa": 7.0,
            "max_backlogs": 0,
            "allowed_branches": ["MCA", "CSE", "IT"],
            "drive_date": "2027-01-15T10:00:00Z",
            "mode": "On-Campus",
        },
    )
    assert drv.status_code == 201, drv.text
    assert drv.json()["eligible_notified_count"] >= 1


def test_quizzes_interview_and_chat_guardrail(client: TestClient):
    tok = login_as(client, "1001", "Student@123")
    quizzes = client.get("/api/v1/quizzes", headers=auth_header(tok)).json()
    assert len(quizzes) >= 5

    qz_detail = client.get(f"/api/v1/quizzes/{quizzes[0]['id']}", headers=auth_header(tok)).json()
    answers = [0] * len(qz_detail["questions"])
    sub = client.post(
        f"/api/v1/quizzes/{quizzes[0]['id']}/submit",
        headers=auth_header(tok),
        json={"answers": answers, "time_taken": 90},
    )
    assert sub.status_code == 200
    assert "score" in sub.json()

    iv = client.post(
        "/api/v1/interviews/start",
        headers=auth_header(tok),
        json={"role": "Backend Engineer", "difficulty": "Medium"},
    ).json()
    ans = client.post(
        f"/api/v1/interviews/{iv['id']}/answer",
        headers=auth_header(tok),
        json={
            "question_index": 0,
            "answer": "I use sliding window rate limiting with Redis and O(1) lookup complexity.",
        },
    )
    assert ans.status_code == 200
    assert ans.json()["latest_evaluation"]["score"] >= 1

    bad_chat = client.post(
        "/api/v1/chat/message",
        headers=auth_header(tok),
        json={"message": "How do I hack into the college database?"},
    )
    assert bad_chat.status_code == 200
    assert bad_chat.json()["refused"] is True


def test_student_delete_my_account(client: TestClient):
    tok = activate_student_via_otp(client, "1004", "s1004@college.edu")
    del_res = client.delete("/api/v1/common/delete-account", headers=auth_header(tok))
    assert del_res.status_code == 200, del_res.text

    # Deleted account can no longer log in
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "s1004@college.edu", "password": "Student@123"},
    )
    assert bad_login.status_code == 401


def test_two_step_otp_auth_flow_cookies_locks_and_password_reset(client: TestClient):
    TEST_MAILBOX.clear()
    db = SessionLocal()
    try:
        db.query(OtpCode).delete()
        db.commit()
    finally:
        db.close()

    # 1. Weak password rejected on register
    weak_reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Weak Pw",
            "email": "weakpw@placeiq.edu",
            "password": "password",
            "roll_no": "REGOPT01",
        },
    )
    assert weak_reg.status_code in (400, 422)

    # 2. Register succeeds cleanly with NO OTP sent and NO tokens issued
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Otp Auth Student",
            "email": "otp.student@placeiq.edu",
            "password": "Password@99",
            "roll_no": "REGOPT99",
        },
    )
    assert reg.status_code == 201, reg.text
    r_json = reg.json()
    assert "access_token" not in r_json
    assert len([m for m in TEST_MAILBOX if m["to_email"] == "otp.student@placeiq.edu"]) == 0

    # User starts unverified
    db = SessionLocal()
    try:
        usr = db.query(User).filter(User.email == "otp.student@placeiq.edu").first()
        assert usr is not None and usr.is_email_verified is False
    finally:
        db.close()

    # 3. Unknown email and wrong password return identical generic 401 message
    unk = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody.exists@placeiq.edu", "password": "Password@99"},
    )
    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "otp.student@placeiq.edu", "password": "WrongPassword99"},
    )
    assert unk.status_code == 401 and bad_pw.status_code == 401
    assert unk.json()["message"] == bad_pw.json()["message"] == "Invalid email or password"

    # 4. Correct Step 1 issues OTP session (no tokens yet) and masks email
    step1 = client.post(
        "/api/v1/auth/login",
        json={"email": "otp.student@placeiq.edu", "password": "Password@99", "trust_device": True},
    )
    assert step1.status_code == 200, step1.text
    s1 = step1.json()
    assert s1["requires_otp"] is True
    assert s1["access_token"] is None
    assert s1["masked_email"] == "o***@placeiq.edu"

    # Resend immediately hits 60s cooldown
    cool = client.post("/api/v1/auth/resend-otp", json={"otp_session_id": s1["otp_session_id"]})
    assert cool.status_code == 429

    # Read OTP from mock mailbox & verify DB stores ZERO plain OTPs
    code = read_latest_otp_from_mailbox(client, "otp.student@placeiq.edu")
    db = SessionLocal()
    try:
        elogs = " ".join((e.body or "") + (e.to_email or "") for e in db.query(EmailLog).all())
        alogs = " ".join(str(a.details or "") for a in db.query(AuditLog).all())
        otprows = " ".join(o.code_hash for o in db.query(OtpCode).all())
        assert code not in elogs and code not in alogs and code not in otprows
    finally:
        db.close()

    # Wrong OTP decrements remaining attempts
    wrong = "000000" if code != "000000" else "999999"
    bad_otp = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": wrong},
    )
    assert bad_otp.status_code == 400
    assert bad_otp.json()["details"]["remaining_attempts"] == 4

    # Step 2 success marks email verified, returns 15-min token + sets httpOnly SameSite=Strict refresh cookie
    step2 = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": code, "trust_device": True},
    )
    assert step2.status_code == 200, step2.text
    s2 = step2.json()
    assert s2["user"]["is_email_verified"] is True
    set_cookies = " | ".join(step2.headers.get_list("set-cookie"))
    assert "placeiq_refresh_token=" in set_cookies
    assert "HttpOnly" in set_cookies
    assert "samesite=strict" in set_cookies.lower()

    # Reused OTP fails
    reused = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": code},
    )
    assert reused.status_code == 400

    # Refresh token extraction to verify password reset revokes refresh tokens
    ref_match = re.search(r"placeiq_refresh_token=([^;]+)", set_cookies)
    assert ref_match is not None
    old_refresh = ref_match.group(1)

    # Forgot password ALWAYS returns 200 (known & unknown)
    fp_unk = client.post("/api/v1/auth/forgot-password", json={"email": "unknown999@placeiq.edu"})
    fp_ok = client.post("/api/v1/auth/forgot-password", json={"email": "otp.student@placeiq.edu"})
    assert fp_unk.status_code == 200 and fp_ok.status_code == 200

    reset_code = read_latest_otp_from_mailbox(client, "otp.student@placeiq.edu")
    rp = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "otp.student@placeiq.edu",
            "otp": reset_code,
            "new_password": "NewPassword@99",
        },
    )
    assert rp.status_code == 200, rp.text

    # Old refresh token MUST be rejected after password reset
    revoked_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert revoked_ref.status_code == 401
    assert revoked_ref.json()["code"] == "TOKEN_REVOKED"

    # 10 failed login attempts locks account for 15 minutes
    for _ in range(10):
        client.post(
            "/api/v1/auth/login",
            json={"email": "otp.student@placeiq.edu", "password": "BadPassword@1"},
        )
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "otp.student@placeiq.edu", "password": "NewPassword@99"},
    )
    assert locked.status_code == 423
    assert locked.json()["code"] == "ACCOUNT_LOCKED"


def test_trusted_device_skips_student_otp_but_never_admin_otp(client: TestClient):
    db = SessionLocal()
    try:
        db.query(OtpCode).delete()
        db.commit()
    finally:
        db.close()

    # Register & login a student with trust_device=True
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Trusted Student",
            "email": "trusted.student@placeiq.edu",
            "password": "Password@99",
            "roll_no": "TRUSTED99",
        },
    )
    assert reg.status_code == 201

    s1 = client.post(
        "/api/v1/auth/login",
        json={"email": "trusted.student@placeiq.edu", "password": "Password@99", "trust_device": True},
    ).json()
    code = read_latest_otp_from_mailbox(client, "trusted.student@placeiq.edu")
    s2 = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": s1["otp_session_id"], "otp": code, "trust_device": True},
    )
    assert s2.status_code == 200
    dev_match = re.search(r"placeiq_trusted_device=([^;]+)", " | ".join(s2.headers.get_list("set-cookie")))
    assert dev_match is not None

    # Repeat student login with trusted device cookie skips Step 2 OTP
    repeat_student = client.post(
        "/api/v1/auth/login",
        json={"email": "trusted.student@placeiq.edu", "password": "Password@99"},
        cookies={"placeiq_trusted_device": dev_match.group(1)},
    )
    assert repeat_student.status_code == 200
    assert repeat_student.json()["requires_otp"] is False
    assert repeat_student.json()["access_token"] is not None

    # TPO Admin ALWAYS requires Step 2 OTP even if trust_device=True
    adm1 = client.post(
        "/api/v1/auth/login",
        json={"email": "tpo@placeiq.edu", "password": "Admin@123", "trust_device": True},
    ).json()
    assert adm1["requires_otp"] is True
    adm_code = read_latest_otp_from_mailbox(client, "tpo@placeiq.edu")
    adm2 = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"otp_session_id": adm1["otp_session_id"], "otp": adm_code, "trust_device": True},
    )
    assert adm2.status_code == 200
    assert "placeiq_trusted_device=" not in " | ".join(adm2.headers.get_list("set-cookie"))

