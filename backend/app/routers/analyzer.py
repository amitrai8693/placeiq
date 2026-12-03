import os
import time
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.recruitment import Company, Job
from app.models.student import Resume, Skill
from app.models.user import User
from app.services.resume_analyzer import analyze_resume, extract_text_from_bytes

router = APIRouter(prefix="/analyzer", tags=["analyzer"])
settings = get_settings()

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = (".pdf", ".docx")


@router.post("/analyze")
async def analyze_uploaded_resume(
    file: UploadFile = File(...),
    jd_text: Optional[str] = Form(default=""),
    job_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    filename = file.filename or "resume.pdf"
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise AppError(400, "INVALID_FILE_TYPE", "Only PDF and DOCX files are supported")

    content = await file.read()
    if len(content) == 0:
        raise AppError(400, "EMPTY_FILE", "Uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise AppError(400, "FILE_TOO_LARGE", "Resume exceeds the 5MB upload limit")

    try:
        extracted_text = extract_text_from_bytes(filename, content)
    except Exception as exc:
        raise AppError(400, "PARSE_ERROR", f"Unable to parse document: {exc}")

    if len(extracted_text.strip()) < 20:
        raise AppError(400, "NO_TEXT_EXTRACTED", "Could not extract readable text from the uploaded file")

    target_jd = jd_text or ""
    job_req_skills = None
    matched_job_title = None
    if job_id:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            comp = db.query(Company).filter(Company.id == job.company_id).first()
            matched_job_title = f"{job.title} @ {comp.name if comp else ''}"
            job_req_skills = list(job.required_skills or [])
            if not target_jd.strip():
                target_jd = f"{job.title}\n{job.description}\nRequired Skills: {', '.join(job_req_skills)}"

    catalog_skills = [s.name for s in db.query(Skill).all()]
    result = analyze_resume(
        text=extracted_text,
        catalog_skills=catalog_skills,
        jd_text=target_jd,
        job_required_skills=job_req_skills,
    )

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = f"u{current_user.id}_{int(time.time())}_{os.path.basename(filename)}"
    saved_path = os.path.join(settings.UPLOAD_DIR, safe_name)
    with open(saved_path, "wb") as f:
        f.write(content)

    record = Resume(
        student_id=current_user.id,
        file_url=f"/uploads/{safe_name}",
        parsed_text=extracted_text[:8000],
        parsed_json={
            **result,
            "filename": filename,
            "matched_job_title": matched_job_title,
        },
        ats_score=result["ats_score"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "filename": filename,
        "matched_job_title": matched_job_title,
        "created_at": record.created_at.isoformat(),
        **result,
    }


@router.get("/history")
def get_analysis_history(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Resume)
        .filter(Resume.student_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": r.id,
            "filename": (r.parsed_json or {}).get("filename", "Resume"),
            "ats_score": r.ats_score,
            "jd_score": ((r.parsed_json or {}).get("jd_match") or {}).get("score", 0),
            "extracted_skills_count": len((r.parsed_json or {}).get("extracted_skills", [])),
            "matched_job_title": (r.parsed_json or {}).get("matched_job_title"),
            "created_at": r.created_at.isoformat(),
            "details": r.parsed_json,
        }
        for r in rows
    ]


@router.get("/open-jobs")
def list_jobs_for_matcher(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(Job, Company)
        .join(Company, Job.company_id == Company.id)
        .filter(Job.status == "open")
        .order_by(Job.package_lpa.desc())
        .all()
    )
    return [
        {
            "id": j.id,
            "title": j.title,
            "company": c.name,
            "required_skills": j.required_skills,
            "description": j.description,
        }
        for j, c in jobs
    ]
