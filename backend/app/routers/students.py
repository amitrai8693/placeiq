from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.errors import AppError
from app.models.student import Certification, Internship, Project, Skill, Student, StudentSkill
from app.models.user import User
from app.schemas.student import (
    CertificationOut,
    CompletenessOut,
    InternshipOut,
    ProjectOut,
    StudentProfileOut,
    StudentProfileUpdate,
    StudentSkillOut,
)

router = APIRouter(prefix="/students", tags=["students"])


def compute_completeness(
    student: Student, skills_cnt: int, proj_cnt: int, intern_cnt: int, cert_cnt: int, has_email: bool
) -> CompletenessOut:
    checks = [
        ("College / personal email added", has_email),
        ("CGPA entered", student.cgpa > 0),
        ("10th percentage entered", student.tenth_pct > 0),
        ("12th percentage entered", student.twelfth_pct > 0),
        ("Phone number added", bool(student.phone.strip())),
        ("GitHub URL added", bool(student.github_url.strip())),
        ("LinkedIn URL added", bool(student.linkedin_url.strip())),
        ("About bio written", len(student.about.strip()) >= 15),
        ("Target role selected", bool(student.target_role.strip())),
        ("At least 3 skills added", skills_cnt >= 3),
        ("At least 1 project added", proj_cnt >= 1),
        ("Internship or certification added", (intern_cnt + cert_cnt) >= 1),
    ]
    passed = sum(1 for _, ok in checks if ok)
    missing = [label for label, ok in checks if not ok]
    pct = round((passed / len(checks)) * 100)

    # Minimum required profile fields to unlock ML Placement Prediction
    ml_checks = [
        ("CGPA (> 0)", student.cgpa > 0),
        ("10th percentage (> 0)", student.tenth_pct > 0),
        ("12th percentage (> 0)", student.twelfth_pct > 0),
        ("At least 3 verified skills", skills_cnt >= 3),
        ("At least 1 project", proj_cnt >= 1),
    ]
    ml_missing = [label for label, ok in ml_checks if not ok]
    return CompletenessOut(
        percentage=pct,
        missing=missing,
        ml_unlocked=(len(ml_missing) == 0),
        ml_missing=ml_missing,
    )


def serialize_profile(db: Session, student: Student) -> StudentProfileOut:
    user = db.query(User).filter(User.id == student.user_id).first()
    skill_rows = (
        db.query(StudentSkill, Skill)
        .join(Skill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.student_id == student.user_id)
        .all()
    )
    skills = [
        StudentSkillOut(
            id=ss.id,
            skill_id=sk.id,
            skill_name=sk.name,
            category=sk.category,
            level=ss.level,
        )
        for ss, sk in skill_rows
    ]
    projects = db.query(Project).filter(Project.student_id == student.user_id).all()
    internships = db.query(Internship).filter(Internship.student_id == student.user_id).all()
    certs = db.query(Certification).filter(Certification.student_id == student.user_id).all()

    completeness = compute_completeness(
        student,
        len(skills),
        len(projects),
        len(internships),
        len(certs),
        bool(user and user.email),
    )

    disp = student.display_name or (user.name if user else "")
    return StudentProfileOut(
        user_id=student.user_id,
        name=disp,
        display_name=disp,
        email=user.email if user else None,
        roll_no=student.roll_no,
        program=student.program,
        year=student.year,
        batch_division=student.batch_division,
        academic_year=student.academic_year,
        semester=student.semester,
        profile_claimed=student.profile_claimed,
        branch=student.branch,
        passout_year=student.passout_year,
        cgpa=student.cgpa,
        backlogs=student.backlogs,
        tenth_pct=student.tenth_pct,
        twelfth_pct=student.twelfth_pct,
        phone=student.phone,
        github_url=student.github_url,
        linkedin_url=student.linkedin_url,
        target_role=student.target_role,
        about=student.about,
        completeness=completeness,
        skills=skills,
        projects=[ProjectOut.model_validate(p) for p in projects],
        internships=[InternshipOut.model_validate(i) for i in internships],
        certifications=[CertificationOut.model_validate(c) for c in certs],
    )


@router.get("/me", response_model=StudentProfileOut)
def get_my_profile(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")
    return serialize_profile(db, student)


@router.put("/me", response_model=StudentProfileOut)
def update_my_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise AppError(404, "STUDENT_NOT_FOUND", "Student profile not found")

    new_name = payload.display_name or payload.name
    if new_name is not None:
        cleaned = " ".join(new_name.strip().split())
        current_user.name = cleaned
        student.display_name = cleaned

    for field in [
        "branch",
        "passout_year",
        "cgpa",
        "backlogs",
        "tenth_pct",
        "twelfth_pct",
        "phone",
        "github_url",
        "linkedin_url",
        "target_role",
        "about",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(student, field, val)

    db.commit()
    db.refresh(student)
    return serialize_profile(db, student)
