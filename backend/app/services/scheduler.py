from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select

from app.core.config import settings
from app.db.models import MedicationReminder, NotificationLog
from app.db.session import SessionLocal


class ReminderScheduler:
    """Persistent DB-backed reminder checker. Uses APScheduler when installed, else lightweight thread."""

    def __init__(self) -> None:
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_run: Optional[datetime] = None
        self._last_checked_count = 0
        self._backend = "none"

    def status(self) -> dict[str, object]:
        return {
            "running": self._running,
            "backend": self._backend,
            "last_run": self._last_run.isoformat() if self._last_run else None,
            "last_checked_due": self._last_checked_count,
        }

    def run_once(self) -> int:
        now = datetime.now(timezone.utc)
        checked = 0
        db = SessionLocal()
        try:
            due_reminders = db.scalars(
                select(MedicationReminder).where(
                    MedicationReminder.status == "scheduled",
                    MedicationReminder.scheduled_at <= now,
                )
            ).all()
            for reminder in due_reminders:
                checked += 1
                existing = db.scalar(
                    select(NotificationLog.id).where(
                        NotificationLog.reminder_id == reminder.id,
                        NotificationLog.channel == "in_app",
                        NotificationLog.status == "attempted",
                    )
                )
                if existing is None:
                    reminder.notification_attempts += 1
                    reminder.last_notification_at = now
                    reminder.delivery_status = "attempted"
                    db.add(
                        NotificationLog(
                            user_id=reminder.patient_id,
                            reminder_id=reminder.id,
                            channel="in_app",
                            status="attempted",
                            detail="Scheduled time reached; awaiting user confirmation.",
                        )
                    )
            if checked:
                db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
        self._last_run = now
        self._last_checked_count = checked
        return checked

    def _loop(self) -> None:
        while self._running:
            self.run_once()
            for _ in range(60):
                if not self._running:
                    break
                time.sleep(1)

    def start(self) -> None:
        if self._running or not settings.enable_scheduler or settings.environment.lower() == "test":
            return
        self._running = True
        try:
            from apscheduler.schedulers.background import BackgroundScheduler

            scheduler = BackgroundScheduler()
            scheduler.add_job(self.run_once, "interval", seconds=60, id="reminder_check", replace_existing=True)
            scheduler.start()
            self._backend = "apscheduler"
        except Exception:
            self._backend = "thread_fallback"
            self._thread = threading.Thread(target=self._loop, daemon=True, name="arogyamitra-scheduler")
            self._thread.start()

    def stop(self) -> None:
        self._running = False


reminder_scheduler = ReminderScheduler()
