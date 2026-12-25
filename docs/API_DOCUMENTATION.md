# ArogyaMitra — API Documentation

Interactive OpenAPI / Swagger UI is served at `http://127.0.0.1:8000/docs` and JSON schema at `/openapi.json`.

All endpoints are versioned under `/api/v1`.

| Group | Method & Path | Auth | Description |
|---|---|---|---|
| Health | `GET /health`, `GET /health/ready` | Public | DB, AI provider, storage & scheduler status |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` | Public / Bearer | Account creation (blocks public admin), Argon2 login, refresh, server-side revocation |
| Profile | `GET /users/profile`, `PUT /users/profile` | Bearer | Patient medical profile & staff professional profile |
| Reference | `GET /reference/languages` | Public | 12 Indian languages with speech & UI metadata |
| Records | `POST/GET /records/documents`, `GET/DELETE /records/documents/{id}`, `POST /records/documents/{id}/process`, `PATCH /records/documents/{id}/review`, `GET /records/documents/{id}/download` | Owner / Assigned Worker / Admin | Private document upload, extraction, review, retry, download |
| Prescriptions | `GET/POST /records/prescriptions` | Owner / Approved Worker / Admin | Verified prescriptions with dosage, frequency, duration, timing |
| History & Timeline | `GET/POST /records/history`, `DELETE /records/history/{id}`, `GET /records/timeline` | Owner / Assigned Worker / Admin | Allergies, conditions, surgeries, unified timeline |
| AI | `POST /ai/translation`, `POST /ai/simplification`, `POST /ai/extract`, `POST /ai/symptoms`, `POST /ai/chat`, `POST /ai/vision`, `GET/DELETE /ai/conversations` | Bearer | Multilingual translation (12 langs), simplification, RAG chat, safety triage |
| Reminders | `GET/POST /reminders`, `PATCH /reminders/{id}/{status}`, `DELETE /reminders/{id}`, `POST /reminders/{id}/doses`, `GET /reminders/adherence`, `GET /reminders/notifications` | Owner / Admin | Persistent reminders, duplicate-proof dose logs, honest delivery status |
| Appointments | `GET /appointments/doctors`, `POST /appointments/slots`, `GET /appointments/doctors/{id}/slots`, `DELETE /appointments/slots/{id}`, `POST /appointments/book`, `GET /appointments`, `PATCH /appointments/{id}/{action}` | Role-enforced | Conflict-free doctor slot booking & confirmation workflow |
| Facilities | `GET /facilities/search` | Public | Curated DB directory + optional OpenStreetMap/Photon/Overpass |
| Emergency | `GET /emergency/contacts`, `GET/POST/DELETE /emergency/personal-contacts`, `GET /emergency/facilities` | Public / Bearer | Verified Indian emergency numbers + personal saved contacts |
| Education | `GET/POST/PUT /content`, `GET/POST/DELETE /education/bookmarks/{id}` | Public / Approved Staff / Admin | 21+ multilingual guides (10 symptom + 11 general) in EN/HI/MR |
| Worker | `GET /worker/patients`, `GET /worker/patients/{id}/translation-history`, `GET /worker/patients/{id}/adherence`, `GET/POST /worker/follow-ups`, `PATCH /worker/follow-ups/{id}/complete` | Approved Worker | Assigned patient management & follow-up monitoring |
| Admin | `GET /admin/analytics`, `GET /admin/system`, `GET /admin/users`, `PATCH /admin/users/{id}/status`, `POST /admin/healthcare-workers/{id}/approve`, `POST /admin/healthcare-workers/{id}/reject`, `POST /admin/patient-access/{p}/workers/{w}`, `GET /admin/assignments`, `GET /admin/audit-logs`, `GET/POST/DELETE /admin/facilities`, `GET/DELETE /admin/content` | Admin only | Aggregated metrics, staff approvals, assignments, monitoring, audit logs |
