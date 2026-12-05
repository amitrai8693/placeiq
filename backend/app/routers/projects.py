from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.student import Certification, Internship, Project
from app.models.user import User
from app.schemas.student import (
    CertificationIn,
    CertificationOut,
    InternshipIn,
    InternshipOut,
    ProjectIn,
    ProjectOut,
)

router = APIRouter(prefix="/projects", tags=["projects-experience"])


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectIn,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    proj = Project(student_id=current_user.id, **payload.model_dump())
    db.add(proj)
    db.commit()
    db.refresh(proj)
    return proj


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectIn,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    proj = db.query(Project).filter(Project.id == project_id, Project.student_id == current_user.id).first()
    if not proj:
        raise AppError(404, "PROJECT_NOT_FOUND", "Project not found")
    for k, v in payload.model_dump().items():
        setattr(proj, k, v)
    db.commit()
    db.refresh(proj)
    return proj


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: int,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    proj = db.query(Project).filter(Project.id == project_id, Project.student_id == current_user.id).first()
    if not proj:
        raise AppError(404, "PROJECT_NOT_FOUND", "Project not found")
    db.delete(proj)
    db.commit()


@router.post("/internships", response_model=InternshipOut, status_code=201)
def create_internship(
    payload: InternshipIn,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    item = Internship(student_id=current_user.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/internships/{internship_id}", status_code=204)
def delete_internship(
    internship_id: int,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    item = db.query(Internship).filter(Internship.id == internship_id, Internship.student_id == current_user.id).first()
    if not item:
        raise AppError(404, "INTERNSHIP_NOT_FOUND", "Internship not found")
    db.delete(item)
    db.commit()


@router.post("/certifications", response_model=CertificationOut, status_code=201)
def create_certification(
    payload: CertificationIn,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    item = Certification(student_id=current_user.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/certifications/{cert_id}", status_code=204)
def delete_certification(
    cert_id: int,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    item = db.query(Certification).filter(Certification.id == cert_id, Certification.student_id == current_user.id).first()
    if not item:
        raise AppError(404, "CERTIFICATION_NOT_FOUND", "Certification not found")
    db.delete(item)
    db.commit()
