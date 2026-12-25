# ArogyaMitra — System Architecture

## Overview

ArogyaMitra follows a modular client–server architecture where a single React + TypeScript Progressive Web App (PWA) communicates with a FastAPI REST backend over `/api/v1`. All identity checks, role-based permissions, patient ownership guards, document processing, AI orchestration, and reminder scheduling execute strictly on the server.

## Component Architecture

```mermaid
flowchart TD
    UI["React + TypeScript PWA (Desktop & Mobile)"] -->|REST / JWT /api/v1| API["FastAPI Backend"]
    API --> MW["Metrics & Security Headers Middleware"]
    API --> AUTH["Auth & RBAC (PyJWT + Argon2 + RevokedToken)"]
    API --> DOCS["Document Processor (pypdf / stream fallback / optional OCR)"]
    API --> AI["AI Adapter (OpenAI / Gemini / Local Glossary Fallback)"]
    API --> SCHED["Reminder Scheduler (APScheduler / Thread Fallback)"]
    API --> NOTIF["Notification Adapter (In-App / Web Push / Twilio SMS)"]
    API --> STOR["Private Storage (Supabase / local private_uploads)"]
    API --> DB[("PostgreSQL (Supabase/Docker) or SQLite (local/test)")]
    API --> OSM["OpenStreetMap (Photon + Overpass) with DB Fallback"]
```

## Authentication Sequence

```mermaid
sequenceDiagram
    actor User
    participant FE as React PWA
    participant BE as FastAPI Auth
    participant DB as Database
    User->>FE: Submit email + password
    FE->>BE: POST /api/v1/auth/login
    BE->>DB: Query user + verify Argon2 hash
    DB-->>BE: User + role + worker_approved
    BE-->>FE: access_token (jti) + refresh_token
    FE->>BE: GET /api/v1/records/documents (Bearer token)
    BE->>DB: Verify jti not in revoked_tokens + role check
    DB-->>BE: Authorized records
    User->>FE: Click Log out
    FE->>BE: POST /api/v1/auth/logout
    BE->>DB: Insert jti into revoked_tokens
```

## Document Processing Workflow

```mermaid
flowchart LR
    A["Patient / Worker Uploads PDF/JPG/PNG"] --> B["Validate MIME, Size & Auth"]
    B --> C["Store Privately (No Public URL)"]
    C --> D["Extract Embedded PDF Text / Optional OCR"]
    D --> E["Identify Document Type & Extract Entities"]
    E --> F["Status: review_required"]
    F --> G["User Reviews & Edits Against Original"]
    G --> H["Translate & Simplify with Safety Warnings"]
    H --> I["Save Verified Record / Optional Reminder"]
```

## Appointment Booking Sequence

```mermaid
sequenceDiagram
    actor Doctor
    actor Patient
    participant API as FastAPI Appointments
    participant DB as Database
    Doctor->>API: POST /api/v1/appointments/slots
    API->>DB: Insert unique availability slots
    Patient->>API: POST /api/v1/appointments/book
    API->>DB: Check slot.is_booked & overlapping active visits
    alt Slot Available
        API->>DB: Mark slot.is_booked=true & create pending appointment
        API-->>Patient: 201 Created (pending)
    else Already Reserved
        API-->>Patient: 409 Conflict
    end
    Doctor->>API: PATCH /api/v1/appointments/{id}/confirm
    API->>DB: Update status=confirmed
```

## Medication Reminder Workflow

```mermaid
flowchart TD
    A["Create Reminder (Manual or from Verified Rx)"] --> B["Save to DB (delivery_status=not_sent)"]
    B --> C["Log in_app=scheduled"]
    C --> D{"Caregiver Consent + Phone?"}
    D -->|Yes + Twilio Set| E["POST Twilio API -> status=accepted"]
    D -->|Yes + No Twilio| F["Honest status=unconfigured"]
    B --> G["Scheduler Checks Due Reminders Every 60s"]
    G --> H["Record Attempted Log (No Duplicates)"]
    H --> I["Patient Logs Dose: taken / skipped / missed"]
```
