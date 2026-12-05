from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.user import JSONType, utcnow


class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True, index=True)
    program = Column(String(32), default="MCA", nullable=False)
    year = Column(String(16), default="FY", nullable=False)
    division = Column(String(4), nullable=False, index=True)
    student_count = Column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("program", "year", "division", name="uq_batch_program_year_div"),
        CheckConstraint("division IN ('A', 'B', 'C', 'D', 'E')", name="ck_batches_division"),
    )


class Student(Base):
    __tablename__ = "students"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    roll_no = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(150), default="", nullable=False)
    program = Column(String(32), default="MCA", nullable=False, index=True)
    year = Column(String(16), default="FY", nullable=False)
    batch_division = Column(String(4), default="A", nullable=False, index=True)
    academic_year = Column(String(16), default="2026-27", nullable=False)
    semester = Column(Integer, default=1, nullable=False)
    profile_claimed = Column(Boolean, default=False, nullable=False, index=True)
    name_hash = Column(String(128), default="", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    branch = Column(String(32), default="MCA", nullable=False, index=True)
    passout_year = Column(Integer, default=2028, nullable=False, index=True)
    cgpa = Column(Float, default=0.0, nullable=False, index=True)
    backlogs = Column(Integer, default=0, nullable=False)
    tenth_pct = Column(Float, default=0.0, nullable=False)
    twelfth_pct = Column(Float, default=0.0, nullable=False)
    phone = Column(String(32), default="", nullable=False)
    github_url = Column(String(255), default="", nullable=False)
    linkedin_url = Column(String(255), default="", nullable=False)
    target_role = Column(String(120), default="Software Development Engineer", nullable=False)
    about = Column(Text, default="", nullable=False)

    __table_args__ = (
        CheckConstraint("cgpa >= 0.0 AND cgpa <= 10.0", name="ck_students_cgpa"),
        CheckConstraint("backlogs >= 0", name="ck_students_backlogs"),
        CheckConstraint("batch_division IN ('A', 'B', 'C', 'D', 'E')", name="ck_students_batch_division"),
    )

    user = relationship("User", back_populates="student")
    skills = relationship("StudentSkill", back_populates="student", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="student", cascade="all, delete-orphan")
    internships = relationship("Internship", back_populates="student", cascade="all, delete-orphan")
    certifications = relationship("Certification", back_populates="student", cascade="all, delete-orphan")
    resumes = relationship("Resume", back_populates="student", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="student", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="student", cascade="all, delete-orphan")
    roadmaps = relationship("Roadmap", back_populates="student", cascade="all, delete-orphan")
    quiz_attempts = relationship("QuizAttempt", back_populates="student", cascade="all, delete-orphan")
    mock_interviews = relationship("MockInterview", back_populates="student", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="student", cascade="all, delete-orphan")


class ImportHistory(Base):
    __tablename__ = "import_history"

    id = Column(Integer, primary_key=True, index=True)
    imported_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, default=0, nullable=False)
    inserted_count = Column(Integer, default=0, nullable=False)
    updated_count = Column(Integer, default=0, nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    batch_counts = Column(JSONType, default=dict, nullable=False)
    status = Column(String(32), default="completed", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class ActivationChallenge(Base):
    __tablename__ = "activation_challenges"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    method = Column(String(32), nullable=False)  # email_otp | phone_otp
    target_masked = Column(String(128), default="", nullable=False)
    otp_hash = Column(String(128), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    verified = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TpoApprovalRequest(Base):
    __tablename__ = "tpo_approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    requested_email = Column(String(255), default="", nullable=False)
    requested_phone = Column(String(32), default="", nullable=False)
    status = Column(String(32), default="pending", nullable=False, index=True)  # pending | approved | rejected
    approval_token_hash = Column(String(128), default="", nullable=False)
    decided_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)


class StudentSkill(Base):
    __tablename__ = "student_skills"

    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(Integer, default=3, nullable=False)

    __table_args__ = (
        UniqueConstraint("student_id", "skill_id", name="uq_student_skill"),
        CheckConstraint("level >= 1 AND level <= 5", name="ck_student_skill_level"),
    )

    student = relationship("Student", back_populates="skills")
    skill = relationship("Skill")


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    description = Column(Text, default="", nullable=False)
    tech_stack = Column(String(255), default="", nullable=False)
    link = Column(String(255), default="", nullable=False)

    student = relationship("Student", back_populates="projects")


class Internship(Base):
    __tablename__ = "internships"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    company = Column(String(160), nullable=False)
    role = Column(String(160), nullable=False)
    duration_months = Column(Integer, default=2, nullable=False)
    description = Column(Text, default="", nullable=False)

    student = relationship("Student", back_populates="internships")


class Certification(Base):
    __tablename__ = "certifications"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    issuer = Column(String(140), nullable=False)
    year = Column(Integer, default=2025, nullable=False)
    link = Column(String(255), default="", nullable=False)

    student = relationship("Student", back_populates="certifications")


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    file_url = Column(String(500), nullable=False)
    parsed_text = Column(Text, default="", nullable=False)
    parsed_json = Column(JSONType, default=dict, nullable=False)
    ats_score = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    student = relationship("Student", back_populates="resumes")
