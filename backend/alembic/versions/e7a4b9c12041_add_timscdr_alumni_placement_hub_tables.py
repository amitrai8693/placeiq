"""add_timscdr_alumni_placement_hub_tables

Revision ID: e7a4b9c12041
Revises: c2d9a1e4b801
Create Date: 2026-12-06 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e7a4b9c12041"
down_revision: Union[str, None] = "c2d9a1e4b801"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "placement_statistics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("passing_year", sa.Integer(), nullable=False),
        sa.Column("program", sa.String(length=64), nullable=False),
        sa.Column("total_students", sa.Integer(), nullable=False),
        sa.Column("placed_count", sa.Integer(), nullable=False),
        sa.Column("internship_only_count", sa.Integer(), nullable=False),
        sa.Column("confirmed_total_count", sa.Integer(), nullable=False),
        sa.Column("on_campus_count", sa.Integer(), nullable=False),
        sa.Column("off_campus_count", sa.Integer(), nullable=False),
        sa.Column("unique_recruiters_count", sa.Integer(), nullable=False),
        sa.Column("highest_package_lpa", sa.Float(), nullable=True),
        sa.Column("average_package_lpa", sa.Float(), nullable=True),
        sa.Column("official_report_url", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("placement_statistics", schema=None) as batch_op:
        batch_op.create_index("ix_placement_statistics_id", ["id"], unique=False)
        batch_op.create_index("ix_placement_statistics_batch_label", ["batch_label"], unique=True)
        batch_op.create_index("ix_placement_statistics_passing_year", ["passing_year"], unique=False)
        batch_op.create_index("ix_placement_statistics_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_placement_statistics_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "placement_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("passing_year", sa.Integer(), nullable=False),
        sa.Column("student_name", sa.String(length=160), nullable=False),
        sa.Column("discipline", sa.String(length=120), nullable=False),
        sa.Column("placement_type", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("employer_name", sa.String(length=200), nullable=False),
        sa.Column("role_title", sa.String(length=150), nullable=True),
        sa.Column("package_lpa", sa.Float(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("placement_records", schema=None) as batch_op:
        batch_op.create_index("ix_placement_records_id", ["id"], unique=False)
        batch_op.create_index("ix_placement_records_batch_label", ["batch_label"], unique=False)
        batch_op.create_index("ix_placement_records_passing_year", ["passing_year"], unique=False)
        batch_op.create_index("ix_placement_records_student_name", ["student_name"], unique=False)
        batch_op.create_index("ix_placement_records_category", ["category"], unique=False)
        batch_op.create_index("ix_placement_records_employer_name", ["employer_name"], unique=False)
        batch_op.create_index("ix_placement_records_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_placement_records_record_hash", ["record_hash"], unique=True)
        batch_op.create_index("ix_placement_records_batch_employer", ["batch_label", "employer_name"], unique=False)

    op.create_table(
        "placement_recruiters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column("industry", sa.String(length=120), nullable=False),
        sa.Column("logo_url", sa.String(length=500), nullable=False),
        sa.Column("has_confirmed_hires", sa.Boolean(), nullable=False),
        sa.Column("confirmed_hires_count", sa.Integer(), nullable=False),
        sa.Column("confirmed_batches", JSONType, nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("placement_recruiters", schema=None) as batch_op:
        batch_op.create_index("ix_placement_recruiters_id", ["id"], unique=False)
        batch_op.create_index("ix_placement_recruiters_company_name", ["company_name"], unique=True)
        batch_op.create_index("ix_placement_recruiters_has_confirmed_hires", ["has_confirmed_hires"], unique=False)
        batch_op.create_index("ix_placement_recruiters_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_placement_recruiters_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "alumni_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("passing_year", sa.Integer(), nullable=True),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("current_company", sa.String(length=200), nullable=False),
        sa.Column("current_designation", sa.String(length=200), nullable=False),
        sa.Column("industry", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("public_profile_url", sa.String(length=500), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=False),
        sa.Column("bio", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("alumni_profiles", schema=None) as batch_op:
        batch_op.create_index("ix_alumni_profiles_id", ["id"], unique=False)
        batch_op.create_index("ix_alumni_profiles_full_name", ["full_name"], unique=False)
        batch_op.create_index("ix_alumni_profiles_passing_year", ["passing_year"], unique=False)
        batch_op.create_index("ix_alumni_profiles_batch_label", ["batch_label"], unique=False)
        batch_op.create_index("ix_alumni_profiles_current_company", ["current_company"], unique=False)
        batch_op.create_index("ix_alumni_profiles_current_designation", ["current_designation"], unique=False)
        batch_op.create_index("ix_alumni_profiles_industry", ["industry"], unique=False)
        batch_op.create_index("ix_alumni_profiles_category", ["category"], unique=False)
        batch_op.create_index("ix_alumni_profiles_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_alumni_profiles_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "alumni_achievements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("alumni_profile_id", sa.Integer(), nullable=True),
        sa.Column("alumni_name", sa.String(length=160), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("achievement_title", sa.String(length=255), nullable=False),
        sa.Column("organization", sa.String(length=200), nullable=False),
        sa.Column("year_awarded", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["alumni_profile_id"], ["alumni_profiles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("alumni_achievements", schema=None) as batch_op:
        batch_op.create_index("ix_alumni_achievements_id", ["id"], unique=False)
        batch_op.create_index("ix_alumni_achievements_alumni_profile_id", ["alumni_profile_id"], unique=False)
        batch_op.create_index("ix_alumni_achievements_alumni_name", ["alumni_name"], unique=False)
        batch_op.create_index("ix_alumni_achievements_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_alumni_achievements_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "alumni_testimonials",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("alumni_name", sa.String(length=160), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("role_company", sa.String(length=255), nullable=False),
        sa.Column("testimonial_text", sa.Text(), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("alumni_testimonials", schema=None) as batch_op:
        batch_op.create_index("ix_alumni_testimonials_id", ["id"], unique=False)
        batch_op.create_index("ix_alumni_testimonials_alumni_name", ["alumni_name"], unique=False)
        batch_op.create_index("ix_alumni_testimonials_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_alumni_testimonials_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "alumni_activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("speaker_name", sa.String(length=200), nullable=False),
        sa.Column("speaker_company", sa.String(length=200), nullable=False),
        sa.Column("event_date", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("alumni_activities", schema=None) as batch_op:
        batch_op.create_index("ix_alumni_activities_id", ["id"], unique=False)
        batch_op.create_index("ix_alumni_activities_title", ["title"], unique=False)
        batch_op.create_index("ix_alumni_activities_activity_type", ["activity_type"], unique=False)
        batch_op.create_index("ix_alumni_activities_academic_year", ["academic_year"], unique=False)
        batch_op.create_index("ix_alumni_activities_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_alumni_activities_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "training_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("speaker_name", sa.String(length=200), nullable=False),
        sa.Column("organization", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("session_date", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("training_sessions", schema=None) as batch_op:
        batch_op.create_index("ix_training_sessions_id", ["id"], unique=False)
        batch_op.create_index("ix_training_sessions_title", ["title"], unique=False)
        batch_op.create_index("ix_training_sessions_category", ["category"], unique=False)
        batch_op.create_index("ix_training_sessions_academic_year", ["academic_year"], unique=False)
        batch_op.create_index("ix_training_sessions_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_training_sessions_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "official_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("file_url", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("official_documents", schema=None) as batch_op:
        batch_op.create_index("ix_official_documents_id", ["id"], unique=False)
        batch_op.create_index("ix_official_documents_title", ["title"], unique=False)
        batch_op.create_index("ix_official_documents_document_type", ["document_type"], unique=False)
        batch_op.create_index("ix_official_documents_batch_label", ["batch_label"], unique=False)
        batch_op.create_index("ix_official_documents_verification_status", ["verification_status"], unique=False)
        batch_op.create_index("ix_official_documents_record_hash", ["record_hash"], unique=True)

    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("source_type", sa.String(length=48), nullable=False),
        sa.Column("access_status", sa.String(length=48), nullable=False),
        sa.Column("robots_policy", sa.String(length=255), nullable=False),
        sa.Column("terms_note", sa.Text(), nullable=False),
        sa.Column("sync_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status", sa.String(length=48), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("data_sources", schema=None) as batch_op:
        batch_op.create_index("ix_data_sources_id", ["id"], unique=False)
        batch_op.create_index("ix_data_sources_url", ["url"], unique=True)

    op.create_table(
        "sync_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triggered_by", sa.Integer(), nullable=True),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("sources_checked", sa.Integer(), nullable=False),
        sa.Column("inserted_count", sa.Integer(), nullable=False),
        sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("unchanged_count", sa.Integer(), nullable=False),
        sa.Column("skipped_count", sa.Integer(), nullable=False),
        sa.Column("pending_review_count", sa.Integer(), nullable=False),
        sa.Column("errors", JSONType, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["triggered_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("sync_history", schema=None) as batch_op:
        batch_op.create_index("ix_sync_history_id", ["id"], unique=False)
        batch_op.create_index("ix_sync_history_started_at", ["started_at"], unique=False)


def downgrade() -> None:
    for table_name in [
        "sync_history",
        "data_sources",
        "official_documents",
        "training_sessions",
        "alumni_activities",
        "alumni_testimonials",
        "alumni_achievements",
        "alumni_profiles",
        "placement_recruiters",
        "placement_records",
        "placement_statistics",
    ]:
        op.drop_table(table_name)
