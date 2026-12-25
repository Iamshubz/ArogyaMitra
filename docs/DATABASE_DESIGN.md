# ArogyaMitra — Database Design & Migrations

ArogyaMitra uses SQLAlchemy 2.0 ORM with Alembic migrations (`0001_initial` through `0007_complete_platform`). All migrations run cleanly on both PostgreSQL and SQLite (using `batch_alter_table`).

## Entity Relationship Diagram

```mermaid
erDiagram
    LANGUAGE_PREFERENCES ||--o{ USERS : prefers
    USERS ||--o| PATIENT_PROFILES : has
    USERS ||--o| HEALTHCARE_WORKER_PROFILES : has
    USERS ||--o{ PATIENT_ACCESS_GRANTS : assigned
    USERS ||--o{ MEDICAL_DOCUMENTS : owns
    USERS ||--o{ PRESCRIPTIONS : receives
    USERS ||--o{ MEDICAL_HISTORY_ENTRIES : logs
    USERS ||--o{ DOCTOR_AVAILABILITY_SLOTS : publishes
    USERS ||--o{ APPOINTMENTS : books
    USERS ||--o{ MEDICATION_REMINDERS : tracks
    MEDICATION_REMINDERS ||--o{ DOSE_LOGS : records
    MEDICATION_REMINDERS ||--o{ NOTIFICATION_LOGS : logs
    USERS ||--o{ AI_CONVERSATIONS : starts
    AI_CONVERSATIONS ||--o{ AI_MESSAGES : contains
    USERS ||--o{ PERSONAL_EMERGENCY_CONTACTS : saves
    USERS ||--o{ BOOKMARKS : creates
    HEALTHCARE_CONTENTS ||--o{ BOOKMARKS : bookmarked
    USERS ||--o{ AUDIT_LOGS : triggers
```

## Migration Chain

1. `0001_initial` — `language_preferences`, `users`, `patient_profiles`, `healthcare_worker_profiles`
2. `0002_healthcare_records` — `patient_access_grants`, `medical_documents`, `prescriptions`, `medical_reports`, `discharge_summaries`, `healthcare_contents`
3. `0003_align_timestamp_nullability` — Align timestamp nullability (updated with `batch_alter_table` for SQLite compatibility)
4. `0004_ai_healthcare_modules` — `document_translations`, `extracted_medical_entities`, `ai_processing_logs`
5. `0005_patient_services` — `medication_reminders`, `bookmarks`, `emergency_contacts`, `healthcare_facilities`
6. `0006_worker_admin_services` — `follow_up_records`
7. `0007_complete_platform` — Seeds 9 extra Indian languages (`bn`, `gu`, `ta`, `te`, `kn`, `ml`, `pa`, `ur`, `or`), extends profiles/documents/prescriptions/content/reminders/facilities, and adds `medical_history_entries`, `ai_conversations`, `ai_messages`, `dose_logs`, `notification_logs`, `doctor_availability_slots`, `appointments`, `personal_emergency_contacts`, `audit_logs`, `revoked_tokens`.

## Integrity & Constraints

- Unique email constraint on `users.email`.
- Unique `(doctor_id, slot_date, start_time)` on `doctor_availability_slots`.
- Unique `(reminder_id, scheduled_for)` on `dose_logs` to prevent duplicate dose logs.
- Unique `(user_id, content_id)` on `bookmarks`.
- Unique `jti` on `revoked_tokens` for server-side logout enforcement.
