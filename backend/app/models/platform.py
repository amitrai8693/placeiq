from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.user import JSONType, utcnow


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    probability = Column(Float, nullable=False)
    risk_level = Column(String(20), nullable=False, index=True)
    predicted_package_band = Column(String(64), default="5-8 LPA", nullable=False)
    factors = Column(JSONType, default=list, nullable=False)
    model_version = Column(String(64), default="v1.0", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    student = relationship("Student", back_populates="predictions")


class RoleCatalog(Base):
    __tablename__ = "roles_catalog"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    required_skills = Column(JSONType, default=list, nullable=False)
    avg_salary_lpa = Column(Float, default=8.0, nullable=False)
    description = Column(Text, default="", nullable=False)


class Roadmap(Base):
    __tablename__ = "roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    target_role = Column(String(120), nullable=False)
    plan = Column(JSONType, default=list, nullable=False)
    progress = Column(JSONType, default=dict, nullable=False)

    student = relationship("Student", back_populates="roadmaps")


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(64), nullable=False, index=True)
    title = Column(String(180), nullable=False)

    questions = relationship("Question", back_populates="quiz", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    options = Column(JSONType, default=list, nullable=False)
    correct_index = Column(Integer, nullable=False)
    explanation = Column(Text, default="", nullable=False)
    difficulty = Column(String(32), default="Medium", nullable=False)

    quiz = relationship("Quiz", back_populates="questions")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    score = Column(Float, nullable=False)
    time_taken = Column(Integer, default=0, nullable=False)
    answers = Column(JSONType, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    student = relationship("Student", back_populates="quiz_attempts")
    quiz = relationship("Quiz")


class MockInterview(Base):
    __tablename__ = "mock_interviews"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(120), nullable=False)
    difficulty = Column(String(32), default="Medium", nullable=False)
    transcript = Column(JSONType, default=list, nullable=False)
    score = Column(Float, default=0.0, nullable=False)
    feedback = Column(JSONType, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    student = relationship("Student", back_populates="mock_interviews")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    student = relationship("Student", back_populates="chat_messages")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    body = Column(Text, nullable=False)
    type = Column(String(48), default="info", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="notifications")


class AlumniStory(Base):
    __tablename__ = "alumni_stories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    batch = Column(Integer, nullable=False, index=True)
    branch = Column(String(32), default="CSE", nullable=False)
    company = Column(String(150), nullable=False, index=True)
    package_lpa = Column(Float, nullable=False)
    story = Column(Text, nullable=False)
    interview_tips = Column(Text, nullable=False)


class PlacementHistory(Base):
    __tablename__ = "placement_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, nullable=True, index=True)
    company = Column(String(150), nullable=False)
    package_lpa = Column(Float, nullable=False)
    year = Column(Integer, nullable=False, index=True)
    # Historical feature snapshot used for ML training (strictly excludes protected attributes)
    cgpa = Column(Float, default=7.5, nullable=False)
    backlogs = Column(Integer, default=0, nullable=False)
    tenth_pct = Column(Float, default=80.0, nullable=False)
    twelfth_pct = Column(Float, default=78.0, nullable=False)
    projects_count = Column(Integer, default=2, nullable=False)
    internships_count = Column(Integer, default=0, nullable=False)
    certifications_count = Column(Integer, default=1, nullable=False)
    skills_count = Column(Integer, default=5, nullable=False)
    avg_skill_level = Column(Float, default=3.2, nullable=False)
    aptitude_avg = Column(Float, default=70.0, nullable=False)
    coding_avg = Column(Float, default=65.0, nullable=False)
    communication_score = Column(Float, default=7.0, nullable=False)
    placed = Column(Integer, default=1, nullable=False, index=True)


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    event_date = Column(DateTime(timezone=True), nullable=True)
    category = Column(String(48), default="General", nullable=False)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(120), nullable=False, index=True)
    target_type = Column(String(64), default="", nullable=False)
    target_id = Column(String(64), default="", nullable=False)
    ip_address = Column(String(64), default="", nullable=False)
    details = Column(JSONType, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (
        Index("ix_audit_logs_created_actor_action", "created_at", "actor_user_id", "action"),
    )


class EmailLog(Base):
    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, index=True)
    to_email = Column(String(255), nullable=False, index=True)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    provider = Column(String(32), default="console", nullable=False)
    delivery_status = Column(String(32), default="sent", nullable=False)
    attempts = Column(Integer, default=1, nullable=False)
    last_error = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
