from __future__ import annotations

"""Idempotent synthetic demo seed script for ArogyaMitra.

Usage:
    cd backend
    .venv/bin/python scripts/seed_demo.py
"""

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import (
    Appointment,
    DoctorAvailabilitySlot,
    DoseLog,
    EmergencyContact,
    HealthcareContent,
    HealthcareFacility,
    HealthcareWorkerProfile,
    LanguagePreference,
    MedicalHistoryEntry,
    MedicationReminder,
    PatientAccessGrant,
    PatientProfile,
    Prescription,
    User,
)
from app.db.session import Base, SessionLocal, engine
from app.services.ai_healthcare import SUPPORTED_LANGUAGES

DEMO_PASSWORD = os.environ.get("AROGYAMITRA_DEMO_PASSWORD", "ArogyaDemo123")

SYMPTOM_GUIDES = [
    ("Fever", "बुखार", "ताप", "A temporary rise in body temperature, often a response to infection.", "Rest, drink oral fluids, wear light clothing. See a doctor if fever lasts over 3 days, is very high, or occurs in infants under 3 months.", "WHO / MoHFW India"),
    ("Cough", "खांसी", "खोकला", "A reflex clearing the airways; commonly caused by colds, allergies, or infections.", "Warm fluids and rest may help soothe mild cough. Consult a clinician if it lasts more than 2 weeks, brings up blood, or causes breathing trouble.", "WHO / National TB Elimination Programme"),
    ("Headache", "सिरदर्द", "डोकेदुखी", "Pain or discomfort in the head or neck, often from tension, dehydration, or fatigue.", "Rest in a quiet room and stay hydrated. Seek urgent care for sudden severe headache, stiff neck, confusion, or weakness.", "WHO / ICMR"),
    ("Stomach pain", "पेट दर्द", "पोटदुखी", "Abdominal discomfort caused by indigestion, gas, infection, or other conditions.", "Avoid spicy foods and sip clean water. Seek medical care for severe pain, persistent vomiting, blood in stool, or high fever.", "MoHFW India"),
    ("Vomiting", "उल्टी", "उलटी", "Forceful emptying of the stomach, frequently due to viral illness or foodborne issues.", "Sip ORS slowly in small amounts after vomiting stops. Seek care immediately if unable to keep liquids down or signs of dehydration appear.", "WHO"),
    ("Diarrhea", "दस्त", "जुलाब", "Loose or watery stools occurring more than three times a day.", "Start ORS immediately to prevent dehydration and continue safe nutrition. Seek urgent care for blood in stool, high fever, or sunken eyes.", "WHO / MoHFW ORS Guidelines"),
    ("Fatigue", "थकान", "थकवा", "Persistent tiredness or lack of energy related to sleep, nutrition, anemia, or illness.", "Maintain balanced meals, adequate sleep, and hydration. See a doctor if fatigue persists over two weeks or worsens.", "WHO"),
    ("Dizziness", "चक्कर आना", "चक्कर येणे", "Feeling lightheaded, unsteady, or faint due to dehydration, low blood sugar, or blood pressure changes.", "Sit or lie down immediately to prevent falls and sip water. Seek emergency care if accompanied by chest pain, slurred speech, or fainting.", "WHO"),
    ("Sore throat", "गले में खराश", "घसा खवखवणे", "Pain, scratchiness, or irritation in the throat, often from viral infections.", "Warm salt-water gargles and warm liquids can soothe discomfort. See a doctor if swallowing is very painful, fever is high, or breathing is hard.", "MoHFW India"),
    ("Breathing difficulty", "सांस लेने में तकलीफ", "श्वास घेण्यास त्रास", "Feeling short of breath or unable to take a full breath — can be an emergency.", "EMERGENCY: Do not delay care. Call 112 immediately or go to the nearest emergency hospital if breathing is labored, lips turn blue, or chest hurts.", "WHO Emergency Care"),
]

EDUCATION_GUIDES = [
    ("Preventive Healthcare", "Handwashing & Personal Hygiene", "हाथ धोना और व्यक्तिगत स्वच्छता", "हात धुणे आणि वैयक्तिक स्वच्छता", "Wash hands with soap and clean water for at least 20 seconds before meals, after using the toilet, and after coughing or sneezing.", "WHO"),
    ("Nutrition", "Balanced Rural Nutrition & Hydration", "संतुलित आहार और पानी", "संतुलित आहार आणि पाणी", "Include seasonal vegetables, pulses, whole grains, and clean drinking water every day. Limit excess salt, sugar, and deep-fried foods.", "NIN / ICMR"),
    ("Diabetes Awareness", "Understanding Blood Sugar & Diabetes", "मधुमेह जागरूकता", "मधुमेह जागरूकता", "Regular screening, balanced meals, daily walking, and taking prescribed medicines on time help manage blood sugar safely.", "MoHFW NPCDCS"),
    ("Blood Pressure", "High Blood Pressure Awareness", "उच्च रक्तचाप जागरूकता", "उच्च रक्तदाब जागरूकता", "High blood pressure often has no obvious symptoms. Reduce salt intake, check blood pressure regularly, and never stop medicines without a doctor's advice.", "WHO / MoHFW"),
    ("Maternal Healthcare", "Antenatal Care & Safe Pregnancy", "मातृ स्वास्थ्य एवं प्रसवपूर्व देखभाल", "मातृ आरोग्य आणि प्रसूतीपूर्व काळजी", "Attend regular antenatal check-ups, take prescribed iron and folic acid tablets, eat nutritious food, and report bleeding or severe swelling immediately.", "MoHFW India"),
    ("Child Healthcare", "Child Immunization & ORS Care", "बच्चों का टीकाकरण और देखभाल", "बाल लसीकरण आणि काळजी", "Follow the national immunization schedule on time. Keep ORS packets at home and seek prompt care for fast breathing or refusal to drink.", "MoHFW UIP"),
    ("Elderly Care", "Healthy Ageing & Fall Prevention", "बुजुर्गों की देखभाल", "ज्येष्ठ नागरिकांची काळजी", "Keep walkways well-lit, monitor vision and hearing, review medicines regularly with a doctor, and maintain gentle daily movement.", "WHO"),
    ("Vaccination", "Why Timely Vaccines Protect Families", "टीकाकरण क्यों ज़रूरी है", "लसीकरण का महत्त्वाचे आहे", "Vaccines train the immune system to prevent serious infections safely. Keep your vaccination card handy for every clinic visit.", "WHO"),
    ("Seasonal Illnesses", "Preventing Monsoon & Mosquito Diseases", "मौसमी बीमारियों से बचाव", "हंगामी आजारांपासून बचाव", "Remove stagnant water around homes, use mosquito nets, boil or filter drinking water, and seek early testing for persistent fever.", "NVBDCP India"),
    ("Mental Well-being", "Managing Stress & Seeking Support", "मानसिक स्वास्थ्य और तनाव प्रबंधन", "मानसिक आरोग्य आणि ताण व्यवस्थापन", "Talking with trusted family, community workers, or healthcare professionals helps manage stress, sadness, or sleep problems. Help is available.", "WHO / Tele-MANAS 14416"),
    ("Medication Safety", "Safe Medicine Use & Adherence", "दवाइयों का सुरक्षित उपयोग", "औषधांचा सुरक्षित वापर", "Always verify medicine name, dose, and timing before taking a dose. Do not share prescription medicines or stop antibiotics early without advice.", "WHO"),
]

EMERGENCY_CONTACTS = [
    ("National Emergency Response", "112", "All India"),
    ("Ambulance Service (Emergency)", "108", "All India"),
    ("Maternal & Child Ambulance", "102", "All India"),
    ("Health Helpline", "104", "State Health Services"),
    ("Women Helpline", "181", "All India"),
    ("Tele-MANAS Mental Health", "14416", "All India"),
]

FACILITIES = [
    ("District Hospital Wardha", "hospital", "+91-7152-240100", "Civil Lines, Wardha, Maharashtra", "Wardha", 20.7453, 78.6022, "Emergency, OPD, Maternity, Lab, X-Ray", True),
    ("Sewagram Primary Health Centre", "phc", "+91-7152-284341", "Sewagram Road, Wardha, Maharashtra", "Wardha", 20.7336, 78.6594, "OPD, Vaccination, Maternal Care, Basic Lab", True),
    ("Deoli Rural Diagnostic Lab", "lab", "+91-7158-255012", "Main Market Road, Deoli, Maharashtra", "Wardha", 20.6601, 78.4810, "Blood Tests, Pathology, Glucose, HbA1c", False),
    ("Jan Aushadhi Kendra — Main Bazaar", "pharmacy", "+91-7152-244220", "Station Road, Wardha, Maharashtra", "Wardha", 20.7480, 78.6085, "Generic Medicines, ORS, Essential Supplies", False),
    ("Pune Rural Community Health Centre", "clinic", "+91-20-26120001", "Hadapsar Link Road, Pune, Maharashtra", "Pune", 18.5089, 73.9259, "General Medicine, Pediatrics, Immunization", True),
]


def ensure_languages(db) -> dict[str, LanguagePreference]:
    existing = {l.code: l for l in db.scalars(select(LanguagePreference)).all()}
    for item in SUPPORTED_LANGUAGES:
        if item["code"] not in existing:
            lang = LanguagePreference(code=item["code"], name=item["name"])
            db.add(lang)
            db.flush()
            existing[item["code"]] = lang
    return existing


def ensure_user(db, email: str, full_name: str, role: str, lang_id: int, phone: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(DEMO_PASSWORD),
            role=role,
            preferred_language_id=lang_id,
            phone_number=phone,
            is_active=True,
        )
        db.add(user)
        db.flush()
    return user


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        langs = ensure_languages(db)
        admin = ensure_user(db, "admin@arogyamitra.demo", "ArogyaMitra Admin", "admin", langs["en"].id, "+91-9000000001")

        # Approved doctor 1
        doc1 = ensure_user(db, "doctor@arogyamitra.demo", "Dr. Ananya Deshmukh", "healthcare_worker", langs["mr"].id, "+91-9000000010")
        if doc1.worker_profile is None:
            db.add(HealthcareWorkerProfile(
                user_id=doc1.id, facility_name="Sewagram Primary Health Centre",
                specialization="General Medicine", designation="Medical Officer",
                is_approved=True, is_doctor=True, approval_status="approved",
                license_number="MMC-DEMO-4521", experience_years=9,
                bio="Focuses on rural primary care, diabetes, and preventive medicine.",
            ))

        # Approved doctor 2
        doc2 = ensure_user(db, "doctor.peds@arogyamitra.demo", "Dr. Rajesh Kulkarni", "healthcare_worker", langs["hi"].id, "+91-9000000011")
        if doc2.worker_profile is None:
            db.add(HealthcareWorkerProfile(
                user_id=doc2.id, facility_name="District Hospital Wardha",
                specialization="Pediatrics", designation="Senior Pediatrician",
                is_approved=True, is_doctor=True, approval_status="approved",
                license_number="MMC-DEMO-7832", experience_years=12,
                bio="Child health, immunization, and nutrition counseling.",
            ))

        # Approved healthcare worker (ASHA/ANM)
        worker = ensure_user(db, "worker@arogyamitra.demo", "Sunita Patil", "healthcare_worker", langs["mr"].id, "+91-9000000020")
        if worker.worker_profile is None:
            db.add(HealthcareWorkerProfile(
                user_id=worker.id, facility_name="Sewagram Sub-Centre",
                specialization="Community Health", designation="ASHA Worker",
                is_approved=True, is_doctor=False, approval_status="approved",
            ))

        # Pending staff account for admin approval demo
        pending = ensure_user(db, "pending.worker@arogyamitra.demo", "Vikram Shinde", "healthcare_worker", langs["hi"].id, "+91-9000000025")
        if pending.worker_profile is None:
            db.add(HealthcareWorkerProfile(
                user_id=pending.id, facility_name="Deoli PHC",
                specialization="General Nursing", designation="Staff Nurse",
                is_approved=False, is_doctor=False, approval_status="pending",
            ))

        # Demo patients
        pat1 = ensure_user(db, "patient@arogyamitra.demo", "Meera Joshi", "patient", langs["mr"].id, "+91-9000000101")
        if pat1.patient_profile is None:
            db.add(PatientProfile(
                user_id=pat1.id, age=46, gender="Female", address="Village Seloo, Wardha",
                blood_group="B+", allergies="Penicillin (mild rash)", chronic_conditions="Hypertension",
                emergency_contact_name="Ramesh Joshi", emergency_contact_phone="+91-9000000199",
            ))
        pat2 = ensure_user(db, "patient2@arogyamitra.demo", "Arjun Verma", "patient", langs["hi"].id, "+91-9000000102")
        if pat2.patient_profile is None:
            db.add(PatientProfile(
                user_id=pat2.id, age=54, gender="Male", address="Deoli, Wardha",
                blood_group="O+", chronic_conditions="Type 2 Diabetes",
                emergency_contact_name="Kavita Verma", emergency_contact_phone="+91-9000000198",
            ))
        db.flush()

        # Assign pat1 to worker
        if db.scalar(select(PatientAccessGrant).where(PatientAccessGrant.worker_id == worker.id, PatientAccessGrant.patient_id == pat1.id)) is None:
            db.add(PatientAccessGrant(worker_id=worker.id, patient_id=pat1.id))

        # Emergency contacts
        if not db.scalars(select(EmergencyContact)).first():
            for name, phone, region in EMERGENCY_CONTACTS:
                db.add(EmergencyContact(name=name, phone_number=phone, region=region, is_verified=True))

        # Healthcare facilities
        if not db.scalars(select(HealthcareFacility)).first():
            for name, ftype, phone, addr, region, lat, lon, services, emerg in FACILITIES:
                db.add(HealthcareFacility(
                    name=name, facility_type=ftype, phone_number=phone, address=addr,
                    region=region, latitude=lat, longitude=lon, services=services,
                    emergency_available=emerg, is_verified=True,
                ))

        # Health education + symptom guides (EN / HI / MR)
        if not db.scalars(select(HealthcareContent)).first():
            today = date.today()
            for title_en, title_hi, title_mr, desc, body, source in SYMPTOM_GUIDES:
                for code, title in (("en", title_en), ("hi", f"{title_hi} ({title_en})"), ("mr", f"{title_mr} ({title_en})")):
                    db.add(HealthcareContent(
                        title=title, description=desc, category="Symptom Guide",
                        language_code=code, body=body, author_id=admin.id,
                        publication_date=today, status="published", source_name=source,
                        translation_status="human" if code == "en" else "machine",
                        reviewed_by="Pending clinical review", is_symptom_guide=True,
                    ))
            for cat, title_en, title_hi, title_mr, body, source in EDUCATION_GUIDES:
                for code, title in (("en", title_en), ("hi", f"{title_hi}"), ("mr", f"{title_mr}")):
                    db.add(HealthcareContent(
                        title=title, description=body[:140], category=cat,
                        language_code=code, body=body, author_id=admin.id,
                        publication_date=today, status="published", source_name=source,
                        translation_status="human" if code == "en" else "machine",
                        reviewed_by="Pending clinical review", is_symptom_guide=False,
                    ))

        # Sample prescriptions & history for pat1
        if not db.scalars(select(Prescription).where(Prescription.patient_id == pat1.id)).first():
            db.add(Prescription(
                patient_id=pat1.id, healthcare_worker_id=doc1.id,
                medication_name="Amlodipine", dosage="5 mg", frequency="Once daily",
                duration="30 days", timing="Morning after food",
                instructions="Take 1 tablet every morning after breakfast for blood pressure.",
                clinician_name="Dr. Ananya Deshmukh", prescription_date=date.today() - timedelta(days=5),
                follow_up_date=date.today() + timedelta(days=25),
                warnings="Do not stop suddenly without consulting your doctor.",
                verified_by_user=True,
            ))
        if not db.scalars(select(MedicalHistoryEntry).where(MedicalHistoryEntry.patient_id == pat1.id)).first():
            db.add(MedicalHistoryEntry(
                patient_id=pat1.id, created_by_id=pat1.id, category="allergy",
                title="Penicillin allergy", details="Reported mild skin rash in 2022.",
                recorded_date=date(2022, 6, 15),
            ))
            db.add(MedicalHistoryEntry(
                patient_id=pat1.id, created_by_id=doc1.id, category="condition",
                title="Hypertension (Blood Pressure)", details="Managed with daily lifestyle care and prescribed tablet.",
                recorded_date=date(2024, 3, 10),
            ))

        # Sample consultation slots for next 3 days
        if not db.scalars(select(DoctorAvailabilitySlot).where(DoctorAvailabilitySlot.doctor_id == doc1.id)).first():
            for day_offset in (1, 2, 3):
                sdate = date.today() + timedelta(days=day_offset)
                for st, et in (("09:00", "09:30"), ("09:30", "10:00"), ("10:00", "10:30"), ("17:00", "17:30")):
                    db.add(DoctorAvailabilitySlot(
                        doctor_id=doc1.id, slot_date=sdate, start_time=st, end_time=et, duration_minutes=30,
                    ))
            db.flush()
            first_slot = db.scalars(select(DoctorAvailabilitySlot).where(DoctorAvailabilitySlot.doctor_id == doc1.id)).first()
            if first_slot:
                first_slot.is_booked = True
                db.add(Appointment(
                    patient_id=pat1.id, doctor_id=doc1.id, slot_id=first_slot.id,
                    appointment_date=first_slot.slot_date, start_time=first_slot.start_time,
                    end_time=first_slot.end_time, status="confirmed",
                    reason="Monthly blood pressure follow-up",
                ))

        # Sample reminders & dose log
        if not db.scalars(select(MedicationReminder).where(MedicationReminder.patient_id == pat1.id)).first():
            now = datetime.now(timezone.utc)
            rem = MedicationReminder(
                patient_id=pat1.id, created_by_id=pat1.id,
                medication_name="Amlodipine", dosage="5 mg",
                instructions="Take 1 tablet after breakfast with water.",
                scheduled_at=now + timedelta(hours=2), repeat_days="daily",
                delivery_status="scheduled",
            )
            db.add(rem)
            db.flush()
            db.add(DoseLog(
                reminder_id=rem.id, patient_id=pat1.id,
                scheduled_for=now - timedelta(days=1), status="taken",
                notes="Taken on time",
            ))

        db.commit()
        print("ArogyaMitra demo seed completed successfully.")
        print(f"Demo accounts use password from AROGYAMITRA_DEMO_PASSWORD (default: {DEMO_PASSWORD}):")
        print("  Admin:   admin@arogyamitra.demo")
        print("  Doctor:  doctor@arogyamitra.demo")
        print("  Worker:  worker@arogyamitra.demo (pending: pending.worker@arogyamitra.demo)")
        print("  Patient: patient@arogyamitra.demo / patient2@arogyamitra.demo")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
