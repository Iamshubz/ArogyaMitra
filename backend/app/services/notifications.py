from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import MedicationReminder, NotificationLog


def notification_status_summary() -> dict[str, object]:
    return {
        "web_push": {
            "configured": settings.web_push_configured,
            "status": "configured" if settings.web_push_configured else "unconfigured",
            "detail": (
                "VAPID keys present. Delivery depends on browser permission."
                if settings.web_push_configured
                else "Set VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY in backend/.env to enable Web Push."
            ),
        },
        "caregiver_sms": {
            "configured": settings.twilio_configured,
            "status": "configured" if settings.twilio_configured else "unconfigured",
            "detail": (
                "Twilio credentials configured. Requires explicit caregiver consent."
                if settings.twilio_configured
                else "Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER to enable SMS."
            ),
        },
    }


def dispatch_reminder_notification(
    db: Session,
    reminder: MedicationReminder,
    channel: str = "in_app",
) -> NotificationLog:
    """Honest notification dispatch: never fabricates delivery."""
    if channel == "sms":
        if not reminder.caregiver_consent or not reminder.caregiver_phone:
            log = NotificationLog(
                user_id=reminder.patient_id,
                reminder_id=reminder.id,
                channel="sms",
                status="failed",
                detail="Caregiver SMS requires explicit caregiver consent and phone number.",
            )
            db.add(log)
            return log
        if not settings.twilio_configured:
            log = NotificationLog(
                user_id=reminder.patient_id,
                reminder_id=reminder.id,
                channel="sms",
                status="unconfigured",
                detail="Twilio credentials are not configured; SMS was not sent.",
            )
            reminder.delivery_status = "unconfigured"
            db.add(log)
            return log
        try:
            response = httpx.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
                auth=(settings.twilio_account_sid or "", settings.twilio_auth_token or ""),
                data={
                    "From": settings.twilio_from_number,
                    "To": reminder.caregiver_phone,
                    "Body": (
                        f"ArogyaMitra medication reminder: {reminder.medication_name} "
                        f"({reminder.dosage}) scheduled at {reminder.scheduled_at.isoformat()}."
                    ),
                },
                timeout=15,
            )
            reminder.notification_attempts += 1
            reminder.last_notification_at = datetime.now(timezone.utc)
            if response.status_code in (200, 201):
                reminder.delivery_status = "accepted"
                log = NotificationLog(
                    user_id=reminder.patient_id,
                    reminder_id=reminder.id,
                    channel="sms",
                    status="accepted",
                    detail="Provider accepted SMS request. Handset delivery not confirmed.",
                )
            else:
                reminder.delivery_status = "failed"
                log = NotificationLog(
                    user_id=reminder.patient_id,
                    reminder_id=reminder.id,
                    channel="sms",
                    status="failed",
                    detail=f"Twilio returned HTTP {response.status_code}.",
                )
        except httpx.HTTPError:
            reminder.notification_attempts += 1
            reminder.last_notification_at = datetime.now(timezone.utc)
            reminder.delivery_status = "failed"
            log = NotificationLog(
                user_id=reminder.patient_id,
                reminder_id=reminder.id,
                channel="sms",
                status="failed",
                detail="Network error contacting Twilio API.",
            )
        db.add(log)
        return log

    if channel == "web_push":
        if not settings.web_push_configured:
            log = NotificationLog(
                user_id=reminder.patient_id,
                reminder_id=reminder.id,
                channel="web_push",
                status="unconfigured",
                detail="Web Push VAPID keys are not configured; browser push was not sent.",
            )
            db.add(log)
            return log
        log = NotificationLog(
            user_id=reminder.patient_id,
            reminder_id=reminder.id,
            channel="web_push",
            status="scheduled",
            detail="VAPID configured; browser subscription required for delivery.",
        )
        db.add(log)
        return log

    log = NotificationLog(
        user_id=reminder.patient_id,
        reminder_id=reminder.id,
        channel="in_app",
        status="scheduled",
        detail="Reminder scheduled in database for in-app display.",
    )
    db.add(log)
    return log
