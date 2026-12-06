import os
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserSession  # noqa: E402
from app.services.timscdr_sync_service import seed_verified_timscdr_data  # noqa: E402


def _make_user_header(email: str, role: str, name: str) -> dict[str, str]:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password("TestStrong#99"),
                role=role,
                status="ACTIVE",
                is_active=True,
                is_email_verified=True,
                token_version=1,
            )
            db.add(user)
            db.flush()
        sess = UserSession(
            user_id=user.id,
            refresh_token_hash="test-refresh-" + email,
            expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        db.add(sess)
        db.commit()
        db.refresh(user)
        db.refresh(sess)
        tok = create_access_token(
            subject=str(user.id),
            role=user.role,
            token_version=user.token_version,
            session_id=sess.id,
        )
        return {"Authorization": f"Bearer {tok}"}
    finally:
        db.close()


@pytest.fixture(scope="module")
def client():
    assert "test_placeiq_pytest.db" in str(engine.url)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def tokens(client):
    return {
        "student": _make_user_header("timscdr.stud@gmail.com", "STUDENT", "Student Tester"),
        "admin": _make_user_header("timscdr.admin@gmail.com", "ADMIN", "Admin Tester"),
        "tpo": _make_user_header("timscdr.tpo@gmail.com", "TPO", "TPO Tester"),
    }


def test_timscdr_seed_idempotent_and_accuracy_rules(client: TestClient, tokens: dict):
    db = SessionLocal()
    try:
        second = seed_verified_timscdr_data(db)
        assert all(v == 0 for v in second.values())
    finally:
        db.close()

    res = client.get("/api/v1/timscdr/overview", headers=tokens["student"])
    assert res.status_code == 200, res.text
    ov = res.json()
    assert ov["total_cohorts"] == 11
    assert ov["confirmed_placements"] == 899
    assert ov["confirmed_recruiters"] == 283
    assert ov["distinguished_alumni_count"] == 39
    assert ov["highest_package_display"] == "Not Publicly Available"
    assert ov["average_package_display"] == "Not Publicly Available"

    al_all = client.get("/api/v1/timscdr/alumni?page_size=60", headers=tokens["student"])
    assert al_all.status_code == 200
    assert all(a["image_url"] for a in al_all.json()["items"])

    stories_res = client.get("/api/v1/timscdr/stories", headers=tokens["student"])
    assert stories_res.status_code == 200
    assert len(stories_res.json()["testimonials"]) == 12
    assert all(t["image_url"] for t in stories_res.json()["testimonials"])

    stats_res = client.get("/api/v1/timscdr/placement-stats", headers=tokens["student"])
    assert stats_res.status_code == 200
    items = stats_res.json()["items"]
    assert len(items) == 11
    for item in items:
        assert item["highest_package_lpa"] is None
        assert item["average_package_lpa"] is None
        assert item["highest_package_display"] == "Not Publicly Available"
        assert item["source_url"].startswith("https://www.timscdrmumbai.in/pdf/placement/")


def test_timscdr_search_filters_pagination_and_privacy(client: TestClient, tokens: dict):
    rec_res = client.get(
        "/api/v1/timscdr/placement-records?batch_label=2023-2025&q=Capgemini&page=1&page_size=5",
        headers=tokens["student"],
    )
    assert rec_res.status_code == 200
    data = rec_res.json()
    assert data["total"] >= 1
    assert len(data["items"]) <= 5
    for row in data["items"]:
        assert row["batch_label"] == "2023-2025"
        assert "Capgemini" in row["employer_name"]
        assert row["package_display"] == "Not Publicly Available"
        assert "Thakur" not in row["student_name"]  # No institute serial no. leaked

    recruiter_res = client.get("/api/v1/timscdr/recruiters?batch_label=2023-2025", headers=tokens["student"])
    assert recruiter_res.status_code == 200
    for rec in recruiter_res.json()["items"]:
        assert rec["has_confirmed_hires"] is True
        assert rec["confirmed_hires_count"] >= 1
        assert "2023-2025" in rec["confirmed_batches"]

    al_res = client.get("/api/v1/timscdr/alumni?passing_year=2009&company=BCCI", headers=tokens["student"])
    assert al_res.status_code == 200
    alumni_items = al_res.json()["items"]
    assert len(alumni_items) == 1
    assert alumni_items[0]["full_name"] == "Devraj Raut"

    det_res = client.get(f"/api/v1/timscdr/alumni/{alumni_items[0]['id']}", headers=tokens["student"])
    assert det_res.status_code == 200
    assert len(det_res.json()["achievements"]) >= 1
    assert "mentoring_sessions" in det_res.json()

    act_res = client.get("/api/v1/timscdr/activities?kind=mock_interviews&q=Nomura", headers=tokens["student"])
    assert act_res.status_code == 200
    assert act_res.json()["total"] >= 1

    gs_res = client.get("/api/v1/common/search?q=Devraj", headers=tokens["student"])
    assert gs_res.status_code == 200
    assert any(a["full_name"] == "Devraj Raut" for a in gs_res.json()["timscdr_alumni"])

    gs_rec = client.get("/api/v1/common/search?q=Capgemini", headers=tokens["student"])
    assert gs_rec.status_code == 200
    assert any(r["company_name"] == "Capgemini" for r in gs_rec.json()["timscdr_recruiters"])

    ap_res = client.get("/api/v1/timscdr/about-placement", headers=tokens["student"])
    assert ap_res.status_code == 200
    ap = ap_res.json()
    assert ap["intro"]["image_url"] == "https://www.timscdrmumbai.in/Placement/MCA00442.JPG"
    assert len(ap["categories"]) == 2
    assert len(ap["cell_roles"]) == 3
    assert len(ap["process_steps"]) == 4
    assert len(ap["statistics_graphs"]) == 4
    assert len(ap["statistics_series"]) == 3
    assert [s["companies_visited"] for s in ap["statistics_series"]] == [50, 41, 34]
    assert [s["max_salary_lpa"] for s in ap["statistics_series"]] == [9.0, 8.7, 10.0]
    assert len(ap["recruiter_logos"]) == 35


def test_timscdr_rbac_manual_import_and_approval_before_publish(client: TestClient, tokens: dict):
    # Student cannot access governance endpoints
    assert client.get("/api/v1/timscdr/sources", headers=tokens["student"]).status_code == 403
    assert client.post("/api/v1/timscdr/sync", json={"auto_approve": False}, headers=tokens["student"]).status_code == 403
    assert client.get("/api/v1/timscdr/pending", headers=tokens["student"]).status_code == 403

    # Manual import starts as pending_review unless auto_approve=True
    imp_body = {
        "target_type": "alumni_profiles",
        "auto_approve": False,
        "payload": {
            "full_name": "Queued Verified Alumnus",
            "passing_year": 2021,
            "batch_label": "Batch 2018-2021",
            "current_company": "Authorized Corp",
            "current_designation": "Staff Engineer",
            "source_url": "https://alumni.timscdrmumbai.in/",
            "source_title": "Authorized Alumni Portal Bulletin",
        },
    }
    imp_res = client.post("/api/v1/timscdr/manual-import", json=imp_body, headers=tokens["tpo"])
    assert imp_res.status_code == 200, imp_res.text
    imported_id = imp_res.json()["item"]["id"]
    assert imp_res.json()["item"]["verification_status"] == "pending_review"

    # Duplicate manual import blocked
    dup_res = client.post("/api/v1/timscdr/manual-import", json=imp_body, headers=tokens["tpo"])
    assert dup_res.status_code == 400

    # Pending record MUST NOT be visible in public alumni directory before approval
    before_pub = client.get("/api/v1/timscdr/alumni?q=Queued+Verified+Alumnus", headers=tokens["student"])
    assert before_pub.status_code == 200
    assert before_pub.json()["total"] == 0

    # Pending record IS visible in /pending
    pend_res = client.get("/api/v1/timscdr/pending", headers=tokens["admin"])
    assert pend_res.status_code == 200
    assert any(p["id"] == imported_id and p["target_type"] == "alumni_profiles" for p in pend_res.json()["items"])

    # Approve and verify publication
    rev_res = client.post(
        "/api/v1/timscdr/review",
        json={"target_type": "alumni_profiles", "item_id": imported_id, "action": "approve"},
        headers=tokens["admin"],
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["item"]["verification_status"] == "verified"

    after_pub = client.get("/api/v1/timscdr/alumni?q=Queued+Verified+Alumnus", headers=tokens["student"])
    assert after_pub.status_code == 200
    assert after_pub.json()["total"] == 1


def test_timscdr_live_sync_detects_new_records_and_logs_errors(client: TestClient, tokens: dict):
    class _FakeResp:
        def __init__(self, payload, status_code=200):
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url: str):
            if "guest-session" in url:
                return _FakeResp(
                    {
                        "2025-2026": [
                            {
                                "id": 99901,
                                "name": "Ms. Industry Speaker",
                                "designation": "Principal Architect, ExampleTech",
                                "topic": "Distributed Systems Architecture Workshop",
                                "date": "2026-01-15",
                                "description": "Live sync test workshop",
                            }
                        ]
                    }
                )
            if "hackathon" in url:
                raise RuntimeError("Simulated upstream timeout")
            return _FakeResp({})

    with patch("app.services.timscdr_sync_service.httpx.Client", _FakeClient):
        res1 = client.post("/api/v1/timscdr/sync", json={"auto_approve": False}, headers=tokens["admin"])
        assert res1.status_code == 200, res1.text
        body1 = res1.json()
        assert body1["inserted_count"] == 1
        assert len(body1["errors"]) == 1
        assert body1["pending_review_count"] >= 1

        # Second run detects same item as unchanged (no duplicates)
        res2 = client.post("/api/v1/timscdr/sync", json={"auto_approve": False}, headers=tokens["admin"])
        assert res2.status_code == 200
        body2 = res2.json()
        assert body2["inserted_count"] == 0
        assert body2["unchanged_count"] >= 1


def test_timscdr_alumni_videos_and_admin_crud(client: TestClient, tokens: dict):
    # Student can read seeded direct MP4 TIMSCDR video only (zero YouTube/Vimeo embeds)
    pub = client.get("/api/v1/timscdr/alumni-videos", headers=tokens["student"])
    assert pub.status_code == 200, pub.text
    items = pub.json()["items"]
    assert len(items) >= 1
    assert items[0]["video_url"] == "https://www.timscdrmumbai.in/images/Carasouel/TIMSCDR-head-web-1.mp4"
    assert items[0]["video_type"] == "mp4"
    assert items[0]["is_featured"] is True
    assert all(it["video_type"] in ("mp4", "uploaded") for it in items)

    assert client.get("/api/v1/timscdr/admin/alumni-videos", headers=tokens["student"]).status_code == 403

    # YouTube, Vimeo, and non-video webpage URLs must be rejected
    for bad_url in (
        "https://www.youtube.com/watch?v=ujCNWbKAlCY",
        "https://vimeo.com/76979871",
        "https://www.timscdrmumbai.in/alumni-testimonials/",
    ):
        bad = client.post(
            "/api/v1/timscdr/admin/alumni-videos",
            headers=tokens["admin"],
            json={
                "alumni_name": "Invalid Source Test",
                "batch_label": "MCA Batch 2020-2022",
                "video_url": bad_url,
            },
        )
        assert bad.status_code == 400, bad.text

    # Admin adds a direct MP4 URL video
    cr = client.post(
        "/api/v1/timscdr/admin/alumni-videos",
        headers=tokens["admin"],
        json={
            "alumni_name": "Ms. Priya Alumnus",
            "batch_label": "MCA Batch 2018-2021",
            "current_company": "Capgemini",
            "current_designation": "Senior Software Engineer",
            "video_url": "https://www.timscdrmumbai.in/videos/priya-testimonial.mp4",
            "display_order": 2,
            "is_featured": False,
        },
    )
    assert cr.status_code == 201, cr.text
    vid_id = cr.json()["id"]
    assert cr.json()["video_type"] == "mp4"
    assert cr.json()["video_url"].endswith(".mp4")

    # Admin uploads an MP4 video file & stream endpoint supports HTTP Range requests
    sample_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    up = client.post(
        "/api/v1/timscdr/admin/alumni-videos/upload",
        headers=tokens["admin"],
        files={"file": ("alumni_demo.mp4", sample_bytes, "video/mp4")},
        data={
            "alumni_name": "Mr. Aarav Uploaded",
            "batch_label": "MCA Batch 2020-2022",
            "current_company": "TCS",
            "current_designation": "Systems Engineer",
            "display_order": 3,
            "is_featured": "false",
        },
    )
    assert up.status_code == 201, up.text
    up_id = up.json()["id"]
    assert up.json()["video_type"] == "uploaded"

    stream = client.get(up.json()["video_url"])
    assert stream.status_code == 200
    assert stream.headers.get("accept-ranges") == "bytes"

    partial = client.get(up.json()["video_url"], headers={"Range": "bytes=0-7"})
    assert partial.status_code == 206
    assert partial.headers.get("content-range") == f"bytes 0-7/{len(sample_bytes)}"
    assert partial.content == sample_bytes[:8]

    # Admin updates featured status & reorders
    ed = client.patch(
        f"/api/v1/timscdr/admin/alumni-videos/{vid_id}",
        headers=tokens["admin"],
        json={"is_featured": True, "current_designation": "Tech Lead"},
    )
    assert ed.status_code == 200
    assert ed.json()["is_featured"] is True
    assert ed.json()["current_designation"] == "Tech Lead"

    ro = client.patch(
        "/api/v1/timscdr/admin/alumni-videos/reorder",
        headers=tokens["admin"],
        json={"ordered_ids": [up_id, vid_id, items[0]["id"]]},
    )
    assert ro.status_code == 200

    # Admin deletes uploaded video & URL video cleanly
    assert client.delete(f"/api/v1/timscdr/admin/alumni-videos/{up_id}", headers=tokens["admin"]).status_code == 204
    assert client.delete(f"/api/v1/timscdr/admin/alumni-videos/{vid_id}", headers=tokens["admin"]).status_code == 204
    assert client.get(up.json()["video_url"]).status_code == 404
