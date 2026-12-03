from sqlalchemy import (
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


class Student(Base):
    __tablename__ = "students"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    roll_no = Column(String(64), unique=True, nullable=False, index=True)
    branch = Column(String(32), nullable=False, index=True)
    batch = Column(Integer, nullable=False, index=True)
    cgpa = Column(Float, default=0.0, nullable=False, index=True)
    backlogs = Column(Integer, default=0, nullable=False)
    tenth_pct = Column(Float, default=0.0, nullable=False)
    twelfth_pct = Column(Float, default=0.0, nullable=False)
    phone = Column(String(32), default="", nullable=False)
    github_url = Column(String(255), default="", nullable=False)
    linkedin_url = Column(String(255), default="", nullable=False)
    target_role = Column(String(120), default="Software Engineer", nullable=False)
    about = Column(Text, default="", nullable=False)

    __table_args__ = (
        CheckConstraint("cgpa >= 0.0 AND cgpa <= 10.0", name="ck_students_cgpa"),
        CheckConstraint("backlogs >= 0", name="ck_students_backlogs"),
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
