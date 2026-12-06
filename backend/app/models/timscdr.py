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


class PlacementStatistic(Base):
    __tablename__ = "placement_statistics"

    id = Column(Integer, primary_key=True, index=True)
    batch_label = Column(String(64), unique=True, nullable=False, index=True)
    passing_year = Column(Integer, nullable=False, index=True)
    program = Column(String(64), default="MCA", nullable=False)
    total_students = Column(Integer, default=0, nullable=False)
    placed_count = Column(Integer, default=0, nullable=False)
    internship_only_count = Column(Integer, default=0, nullable=False)
    confirmed_total_count = Column(Integer, default=0, nullable=False)
    on_campus_count = Column(Integer, default=0, nullable=False)
    off_campus_count = Column(Integer, default=0, nullable=False)
    unique_recruiters_count = Column(Integer, default=0, nullable=False)
    highest_package_lpa = Column(Float, nullable=True)
    average_package_lpa = Column(Float, nullable=True)
    official_report_url = Column(String(500), default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class PlacementRecord(Base):
    __tablename__ = "placement_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_label = Column(String(64), nullable=False, index=True)
    passing_year = Column(Integer, nullable=False, index=True)
    student_name = Column(String(160), nullable=False, index=True)
    discipline = Column(String(120), default="Master of Computer Application", nullable=False)
    placement_type = Column(String(120), default="", nullable=False)
    category = Column(String(64), default="Final Placement", nullable=False, index=True)
    employer_name = Column(String(200), nullable=False, index=True)
    role_title = Column(String(150), nullable=True)
    package_lpa = Column(Float, nullable=True)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_placement_records_batch_employer", "batch_label", "employer_name"),
    )


class PlacementRecruiter(Base):
    __tablename__ = "placement_recruiters"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200), unique=True, nullable=False, index=True)
    industry = Column(String(120), default="Not Publicly Available", nullable=False)
    logo_url = Column(String(500), default="", nullable=False)
    has_confirmed_hires = Column(Boolean, default=True, nullable=False, index=True)
    confirmed_hires_count = Column(Integer, default=0, nullable=False)
    confirmed_batches = Column(JSONType, default=list, nullable=False)
    notes = Column(Text, default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AlumniProfile(Base):
    __tablename__ = "alumni_profiles"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(160), nullable=False, index=True)
    passing_year = Column(Integer, nullable=True, index=True)
    batch_label = Column(String(64), default="Not Publicly Available", nullable=False, index=True)
    current_company = Column(String(200), default="Not Publicly Available", nullable=False, index=True)
    current_designation = Column(String(200), default="Not Publicly Available", nullable=False, index=True)
    industry = Column(String(100), default="Not Publicly Available", nullable=False, index=True)
    category = Column(String(64), default="Distinguished Alumni", nullable=False, index=True)
    public_profile_url = Column(String(500), default="", nullable=False)
    image_url = Column(String(500), default="", nullable=False)
    bio = Column(Text, default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    achievements = relationship("AlumniAchievement", back_populates="profile", cascade="all, delete-orphan")


class AlumniAchievement(Base):
    __tablename__ = "alumni_achievements"

    id = Column(Integer, primary_key=True, index=True)
    alumni_profile_id = Column(Integer, ForeignKey("alumni_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    alumni_name = Column(String(160), nullable=False, index=True)
    batch_label = Column(String(64), default="", nullable=False)
    achievement_title = Column(String(255), nullable=False)
    organization = Column(String(200), default="", nullable=False)
    year_awarded = Column(String(32), default="", nullable=False)
    description = Column(Text, default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile = relationship("AlumniProfile", back_populates="achievements")


class AlumniTestimonial(Base):
    __tablename__ = "alumni_testimonials"

    id = Column(Integer, primary_key=True, index=True)
    alumni_name = Column(String(160), nullable=False, index=True)
    batch_label = Column(String(64), default="Not Publicly Available", nullable=False)
    role_company = Column(String(255), default="", nullable=False)
    testimonial_text = Column(Text, nullable=False)
    image_url = Column(String(500), default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AlumniActivity(Base):
    __tablename__ = "alumni_activities"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    activity_type = Column(String(64), nullable=False, index=True)  # Alumni Interaction | Mentorship | Industrial Visit | Hackathon
    speaker_name = Column(String(200), default="", nullable=False)
    speaker_company = Column(String(200), default="", nullable=False)
    event_date = Column(String(64), default="", nullable=False)
    description = Column(Text, default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False, index=True)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class TrainingSession(Base):
    __tablename__ = "training_sessions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    speaker_name = Column(String(200), default="Not Publicly Available", nullable=False)
    organization = Column(String(200), default="Not Publicly Available", nullable=False)
    category = Column(String(80), nullable=False, index=True)  # Pre-Placement Training | Mock Interview | Guest Lecture | Tech Session | Career Development | Personal Development
    session_date = Column(String(64), default="", nullable=False)
    description = Column(Text, default="", nullable=False)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False, index=True)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class OfficialDocument(Base):
    __tablename__ = "official_documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    document_type = Column(String(64), nullable=False, index=True)
    batch_label = Column(String(64), default="", nullable=False, index=True)
    file_url = Column(String(500), nullable=False)
    summary = Column(Text, default="", nullable=False)
    page_count = Column(Integer, nullable=True)

    source_url = Column(String(500), nullable=False)
    source_title = Column(String(255), nullable=False)
    collected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    academic_year = Column(String(64), default="", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False, index=True)
    record_hash = Column(String(64), unique=True, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(180), nullable=False)
    url = Column(String(500), unique=True, nullable=False, index=True)
    source_type = Column(String(48), nullable=False)  # webpage | pdf | json_api | portal_restricted
    access_status = Column(String(48), default="public_accessible", nullable=False)
    robots_policy = Column(String(255), default="", nullable=False)
    terms_note = Column(Text, default="", nullable=False)
    sync_enabled = Column(Boolean, default=True, nullable=False)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_status = Column(String(48), default="pending", nullable=False)
    last_error = Column(Text, default="", nullable=False)
    record_count = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class SyncHistory(Base):
    __tablename__ = "sync_history"

    id = Column(Integer, primary_key=True, index=True)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    triggered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    mode = Column(String(32), default="manual_sync", nullable=False)
    status = Column(String(32), default="running", nullable=False)
    sources_checked = Column(Integer, default=0, nullable=False)
    inserted_count = Column(Integer, default=0, nullable=False)
    updated_count = Column(Integer, default=0, nullable=False)
    unchanged_count = Column(Integer, default=0, nullable=False)
    skipped_count = Column(Integer, default=0, nullable=False)
    pending_review_count = Column(Integer, default=0, nullable=False)
    errors = Column(JSONType, default=list, nullable=False)
    summary = Column(Text, default="", nullable=False)


class AlumniVideo(Base):
    __tablename__ = "alumni_videos"

    id = Column(Integer, primary_key=True, index=True)
    alumni_name = Column(String(160), nullable=False, index=True)
    batch_label = Column(String(64), default="MCA Alumni", nullable=False)
    current_company = Column(String(200), default="", nullable=False)
    current_designation = Column(String(200), default="", nullable=False)
    video_type = Column(String(32), default="mp4", nullable=False)  # mp4 | uploaded | youtube | vimeo
    video_url = Column(String(600), nullable=False)
    poster_url = Column(String(600), default="", nullable=False)
    background_image_url = Column(
        String(600),
        default="https://www.timscdrmumbai.in/Infra/Image.jpg.jpeg",
        nullable=False,
    )
    display_order = Column(Integer, default=1, nullable=False, index=True)
    is_featured = Column(Boolean, default=False, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    source_url = Column(String(500), default="https://www.timscdrmumbai.in/", nullable=False)
    source_title = Column(String(255), default="TIMSCDR Official Website", nullable=False)
    verification_status = Column(String(32), default="verified", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
