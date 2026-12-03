from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.user import JSONType, utcnow


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), unique=True, nullable=False, index=True)
    industry = Column(String(100), nullable=False)
    website = Column(String(255), default="", nullable=False)
    description = Column(Text, default="", nullable=False)
    logo_url = Column(String(500), default="", nullable=False)

    jobs = relationship("Job", back_populates="company", cascade="all, delete-orphan")
    recruiters = relationship("Recruiter", back_populates="company", cascade="all, delete-orphan")


class Recruiter(Base):
    __tablename__ = "recruiters"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)

    user = relationship("User", back_populates="recruiter")
    company = relationship("Company", back_populates="recruiters")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False, index=True)
    description = Column(Text, nullable=False)
    required_skills = Column(JSONType, default=list, nullable=False)
    package_lpa = Column(Float, default=6.0, nullable=False)
    location = Column(String(120), default="Bengaluru", nullable=False)
    job_type = Column(String(40), default="Full-Time", nullable=False)
    min_cgpa = Column(Float, default=6.0, nullable=False)
    max_backlogs = Column(Integer, default=0, nullable=False)
    allowed_branches = Column(JSONType, default=list, nullable=False)
    deadline = Column(DateTime(timezone=True), nullable=False, index=True)
    status = Column(String(32), default="open", nullable=False, index=True)

    company = relationship("Company", back_populates="jobs")
    drives = relationship("Drive", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")


class Drive(Base):
    __tablename__ = "drives"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    drive_date = Column(DateTime(timezone=True), nullable=False, index=True)
    mode = Column(String(40), default="On-Campus", nullable=False)
    rounds = Column(JSONType, default=list, nullable=False)
    status = Column(String(32), default="scheduled", nullable=False, index=True)

    job = relationship("Job", back_populates="drives")


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), default="applied", nullable=False, index=True)
    match_score = Column(Float, default=0.0, nullable=False)
    remarks = Column(Text, default="", nullable=False)
    interview_date = Column(DateTime(timezone=True), nullable=True)
    applied_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("student_id", "job_id", name="uq_student_job_app"),
        CheckConstraint(
            "status IN ('applied', 'shortlisted', 'interview', 'selected', 'rejected')",
            name="ck_application_status",
        ),
        Index("ix_applications_job_status", "job_id", "status"),
    )

    student = relationship("Student", back_populates="applications")
    job = relationship("Job", back_populates="applications")
