"""Extend schema for doctors, appointments, document processing, AI chats, dose logs, audit logs, and multilingual metadata."""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0007_complete_platform"
down_revision = "0006_worker_admin_services"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Seed additional supported Indian languages idempotently
    lang_table = sa.table(
        "language_preferences",
        sa.column("code", sa.String),
        sa.column("name", sa.String),
    )
    conn = op.get_bind()
    existing_codes = {
        row[0] for row in conn.execute(sa.text("SELECT code FROM language_preferences")).fetchall()
    }
    extra_langs = [
        {"code": "bn", "name": "Bengali"},
        {"code": "gu", "name": "Gujarati"},
        {"code": "ta", "name": "Tamil"},
        {"code": "te", "name": "Telugu"},
        {"code": "kn", "name": "Kannada"},
        {"code": "ml", "name": "Malayalam"},
        {"code": "pa", "name": "Punjabi"},
        {"code": "ur", "name": "Urdu"},
        {"code": "or", "name": "Odia"},
    ]
    to_insert = [item for item in extra_langs if item["code"] not in existing_codes]
    if to_insert:
        op.bulk_insert(lang_table, to_insert)

    # PatientProfile extensions
    with op.batch_alter_table("patient_profiles") as batch:
        batch.add_column(sa.Column("blood_group", sa.String(10), nullable=True))
        batch.add_column(sa.Column("allergies", sa.Text(), nullable=True))
        batch.add_column(sa.Column("chronic_conditions", sa.Text(), nullable=True))
        batch.add_column(sa.Column("emergency_contact_name", sa.String(120), nullable=True))
        batch.add_column(sa.Column("emergency_contact_phone", sa.String(30), nullable=True))

    # HealthcareWorkerProfile extensions (supports doctors as a specialized subtype)
    with op.batch_alter_table("healthcare_worker_profiles") as batch:
        batch.add_column(sa.Column("is_doctor", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("approval_status", sa.String(20), nullable=False, server_default="pending"))
        batch.add_column(sa.Column("rejection_reason", sa.String(300), nullable=True))
        batch.add_column(sa.Column("license_number", sa.String(100), nullable=True))
        batch.add_column(sa.Column("experience_years", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("bio", sa.Text(), nullable=True))

    # MedicalDocument processing extensions
    with op.batch_alter_table("medical_documents") as batch:
        batch.add_column(sa.Column("processing_status", sa.String(30), nullable=False, server_default="uploaded"))
        batch.add_column(sa.Column("extracted_text", sa.Text(), nullable=True))
        batch.add_column(sa.Column("structured_data_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("simplified_explanation", sa.Text(), nullable=True))
        batch.add_column(sa.Column("translated_explanation", sa.Text(), nullable=True))
        batch.add_column(sa.Column("target_language", sa.String(10), nullable=True))
        batch.add_column(sa.Column("processing_error", sa.Text(), nullable=True))
        batch.add_column(sa.Column("reviewed_by_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))

    # Prescription structured fields
    with op.batch_alter_table("prescriptions") as batch:
        batch.add_column(sa.Column("frequency", sa.String(100), nullable=True))
        batch.add_column(sa.Column("duration", sa.String(100), nullable=True))
        batch.add_column(sa.Column("timing", sa.String(100), nullable=True))
        batch.add_column(sa.Column("clinician_name", sa.String(160), nullable=True))
        batch.add_column(sa.Column("follow_up_date", sa.Date(), nullable=True))
        batch.add_column(sa.Column("warnings", sa.Text(), nullable=True))
        batch.add_column(sa.Column("verified_by_user", sa.Boolean(), nullable=False, server_default=sa.false()))

    # HealthcareContent metadata
    with op.batch_alter_table("healthcare_contents") as batch:
        batch.add_column(sa.Column("status", sa.String(20), nullable=False, server_default="published"))
        batch.add_column(sa.Column("source_name", sa.String(200), nullable=True))
        batch.add_column(sa.Column("source_url", sa.String(500), nullable=True))
        batch.add_column(sa.Column("translation_status", sa.String(20), nullable=False, server_default="human"))
        batch.add_column(sa.Column("reviewed_by", sa.String(160), nullable=True))
        batch.add_column(sa.Column("is_symptom_guide", sa.Boolean(), nullable=False, server_default=sa.false()))

    # MedicationReminder extensions
    with op.batch_alter_table("medication_reminders") as batch:
        batch.add_column(sa.Column("repeat_days", sa.String(60), nullable=False, server_default="daily"))
        batch.add_column(sa.Column("timezone", sa.String(60), nullable=False, server_default="Asia/Kolkata"))
        batch.add_column(sa.Column("caregiver_consent", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("caregiver_phone", sa.String(30), nullable=True))
        batch.add_column(sa.Column("prescription_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("notification_attempts", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("last_notification_at", sa.DateTime(timezone=True), nullable=True))

    # HealthcareFacility extensions
    with op.batch_alter_table("healthcare_facilities") as batch:
        batch.add_column(sa.Column("latitude", sa.Float(), nullable=True))
        batch.add_column(sa.Column("longitude", sa.Float(), nullable=True))
        batch.add_column(sa.Column("services", sa.Text(), nullable=True))
        batch.add_column(sa.Column("emergency_available", sa.Boolean(), nullable=True))

    # New tables
    op.create_table(
        "medical_history_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("recorded_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_medical_history_patient_date", "medical_history_entries", ["patient_id", "recorded_date"])

    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False, server_default="New conversation"),
        sa.Column("language_code", sa.String(10), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_ai_conversations_user", "ai_conversations", ["user_id", "updated_at"])

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources_json", sa.Text(), nullable=True),
        sa.Column("urgent_flag", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("provider", sa.String(40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_ai_messages_conversation", "ai_messages", ["conversation_id", "created_at"])

    op.create_table(
        "dose_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reminder_id", sa.Integer(), sa.ForeignKey("medication_reminders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("notes", sa.String(300), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("reminder_id", "scheduled_for", name="uq_dose_log_reminder_scheduled"),
    )
    op.create_index("ix_dose_logs_patient_date", "dose_logs", ["patient_id", "scheduled_for"])

    op.create_table(
        "notification_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reminder_id", sa.Integer(), sa.ForeignKey("medication_reminders.id", ondelete="SET NULL"), nullable=True),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("detail", sa.String(400), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_notification_logs_user", "notification_logs", ["user_id", "created_at"])

    op.create_table(
        "doctor_availability_slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("slot_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.String(10), nullable=False),
        sa.Column("end_time", sa.String(10), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("is_booked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("doctor_id", "slot_date", "start_time", name="uq_doctor_slot_time"),
    )
    op.create_index("ix_doctor_slots_date", "doctor_availability_slots", ["doctor_id", "slot_date"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("slot_id", sa.Integer(), sa.ForeignKey("doctor_availability_slots.id"), nullable=True),
        sa.Column("appointment_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.String(10), nullable=False),
        sa.Column("end_time", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("doctor_notes", sa.Text(), nullable=True),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("follow_up_instructions", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_appointments_patient_status", "appointments", ["patient_id", "status"])
    op.create_index("ix_appointments_doctor_status", "appointments", ["doctor_id", "status"])

    op.create_table(
        "personal_emergency_contacts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("relationship", sa.String(80), nullable=True),
        sa.Column("phone_number", sa.String(30), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_personal_emergency_user", "personal_emergency_contacts", ["user_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(60), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("details", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("jti", sa.String(80), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)


def downgrade() -> None:
    op.drop_table("revoked_tokens")
    op.drop_table("audit_logs")
    op.drop_table("personal_emergency_contacts")
    op.drop_table("appointments")
    op.drop_table("doctor_availability_slots")
    op.drop_table("notification_logs")
    op.drop_table("dose_logs")
    op.drop_table("ai_messages")
    op.drop_table("ai_conversations")
    op.drop_table("medical_history_entries")
    with op.batch_alter_table("healthcare_facilities") as batch:
        batch.drop_column("emergency_available")
        batch.drop_column("services")
        batch.drop_column("longitude")
        batch.drop_column("latitude")
    with op.batch_alter_table("medication_reminders") as batch:
        batch.drop_column("last_notification_at")
        batch.drop_column("notification_attempts")
        batch.drop_column("prescription_id")
        batch.drop_column("caregiver_phone")
        batch.drop_column("caregiver_consent")
        batch.drop_column("timezone")
        batch.drop_column("repeat_days")
    with op.batch_alter_table("healthcare_contents") as batch:
        batch.drop_column("is_symptom_guide")
        batch.drop_column("reviewed_by")
        batch.drop_column("translation_status")
        batch.drop_column("source_url")
        batch.drop_column("source_name")
        batch.drop_column("status")
    with op.batch_alter_table("prescriptions") as batch:
        batch.drop_column("verified_by_user")
        batch.drop_column("warnings")
        batch.drop_column("follow_up_date")
        batch.drop_column("clinician_name")
        batch.drop_column("timing")
        batch.drop_column("duration")
        batch.drop_column("frequency")
    with op.batch_alter_table("medical_documents") as batch:
        batch.drop_column("reviewed_at")
        batch.drop_column("reviewed_by_id")
        batch.drop_column("processing_error")
        batch.drop_column("target_language")
        batch.drop_column("translated_explanation")
        batch.drop_column("simplified_explanation")
        batch.drop_column("structured_data_json")
        batch.drop_column("extracted_text")
        batch.drop_column("processing_status")
    with op.batch_alter_table("healthcare_worker_profiles") as batch:
        batch.drop_column("bio")
        batch.drop_column("experience_years")
        batch.drop_column("license_number")
        batch.drop_column("rejection_reason")
        batch.drop_column("approval_status")
        batch.drop_column("is_doctor")
    with op.batch_alter_table("patient_profiles") as batch:
        batch.drop_column("emergency_contact_phone")
        batch.drop_column("emergency_contact_name")
        batch.drop_column("chronic_conditions")
        batch.drop_column("allergies")
        batch.drop_column("blood_group")
