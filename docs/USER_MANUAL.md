# ArogyaMitra — User Manual

## Demo Accounts (Local Development Only)

After running `python scripts/seed_demo.py`, all synthetic accounts use `AROGYAMITRA_DEMO_PASSWORD` (default: `ArogyaDemo123`):

- **Administrator:** `admin@arogyamitra.demo`
- **Doctor (Verified):** `doctor@arogyamitra.demo` / `doctor.peds@arogyamitra.demo`
- **Healthcare Worker (Approved):** `worker@arogyamitra.demo`
- **Healthcare Worker (Pending):** `pending.worker@arogyamitra.demo`
- **Patient:** `patient@arogyamitra.demo` / `patient2@arogyamitra.demo`

## Portal Guides

- **Patients:** Use the sidebar (or mobile bottom nav: Home, Records, AI, Reminders, Profile) to upload medical documents, review extracted fields, translate/simplify text in 12 Indian languages, ask the AI Assistant, use Voice Assistant, browse 10 symptom guides & 11+ education topics, track medications, book verified doctor slots, search nearby clinics/labs, and call emergency services (112/108/102).
- **Doctors:** Publish consultation availability slots, confirm/decline appointment requests, record consultation notes and follow-up instructions, and review assigned patients.
- **Healthcare Workers:** Review assigned patients, check medication adherence, upload guidance documents, add prescriptions, and manage follow-up visits.
- **Administrators:** Approve or reject pending doctors and workers, assign patients to workers, manage content & facility directory entries, monitor live API metrics/scheduler/storage health, and inspect audit logs.
