import io
import os
import sys
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def login_as(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health_and_openapi(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert client.get("/docs").status_code == 200


def test_rbac_blocks_cross_role_access_with_403(client: TestClient):
    student_tok = login_as(client, "student1@placeiq.edu", "Student@123")
    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")
    recruiter_tok = login_as(client, "recruiter1@techcorp.com", "Recruiter@123")

    # Student blocked from admin & recruiter
    assert client.get("/api/v1/admin/analytics", headers=auth_header(student_tok)).status_code == 403
    assert client.get("/api/v1/recruiter/jobs", headers=auth_header(student_tok)).status_code == 403

    # Recruiter blocked from admin & student profile
    assert client.get("/api/v1/admin/drives", headers=auth_header(recruiter_tok)).status_code == 403
    assert client.get("/api/v1/students/me", headers=auth_header(recruiter_tok)).status_code == 403

    # Admin blocked from student-only apply & recruiter-only company
    assert client.get("/api/v1/recruiter/company", headers=auth_header(admin_tok)).status_code == 403
    assert client.get("/api/v1/students/me", headers=auth_header(admin_tok)).status_code == 403


def test_student_profile_skills_and_ml_what_if(client: TestClient):
    tok = login_as(client, "student2@placeiq.edu", "Student@123")
    prof = client.get("/api/v1/students/me", headers=auth_header(tok))
    assert prof.status_code == 200
    assert "completeness" in prof.json()

    pred = client.get("/api/v1/predictions/me", headers=auth_header(tok))
    assert pred.status_code == 200
    data = pred.json()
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
    tok = login_as(client, "student1@placeiq.edu", "Student@123")
    bad = client.post(
        "/api/v1/analyzer/analyze",
        headers=auth_header(tok),
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # Generate valid PDF in memory
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf)
    st = getSampleStyleSheet()["Normal"]
    doc.build([
        Paragraph("Aarav Sharma | student1@placeiq.edu | https://github.com/aarav", st),
        Paragraph("EDUCATION", st),
        Paragraph("B.Tech CSE CGPA 8.7", st),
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
    tok = login_as(client, "student3@placeiq.edu", "Student@123")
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

    # Find an ineligible job and verify apply is blocked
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


def test_tpo_csv_import_and_drive_creation(client: TestClient):
    import time
    suffix = int(time.time() * 1000) % 1000000
    admin_tok = login_as(client, "tpo@placeiq.edu", "Admin@123")
    csv_body = (
        "name,email,roll_no,branch,batch,cgpa\n"
        f"Pytest Valid,pytest.valid.{suffix}@placeiq.edu,PT26{suffix},CSE,2026,8.2\n"
        "Pytest Invalid,bad-email,PT2026BAD,CSE,2026,12.0\n"
    )
    imp = client.post(
        "/api/v1/admin/students/import-csv",
        headers=auth_header(admin_tok),
        files={"file": ("roster.csv", csv_body.encode("utf-8"), "text/csv")},
    )
    assert imp.status_code == 200, imp.text
    assert imp.json()["imported_count"] == 1
    assert imp.json()["error_count"] == 1

    drv = client.post(
        "/api/v1/admin/drives",
        headers=auth_header(admin_tok),
        json={
            "company_id": 1,
            "title": "Pytest Campus Drive",
            "package_lpa": 11.0,
            "min_cgpa": 7.0,
            "max_backlogs": 0,
            "allowed_branches": ["CSE", "IT"],
            "drive_date": "2027-01-15T10:00:00Z",
            "mode": "On-Campus",
        },
    )
    assert drv.status_code == 201
    assert drv.json()["eligible_notified_count"] > 0


def test_quizzes_interview_and_chat_guardrail(client: TestClient):
    tok = login_as(client, "student1@placeiq.edu", "Student@123")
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

    # Mock interview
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

    # Chatbot safety guardrail
    bad_chat = client.post(
        "/api/v1/chat/message",
        headers=auth_header(tok),
        json={"message": "How do I hack into the college database?"},
    )
    assert bad_chat.status_code == 200
    assert bad_chat.json()["refused"] is True
