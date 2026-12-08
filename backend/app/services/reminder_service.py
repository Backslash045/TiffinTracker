from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlmodel import Session, select
from app.config import settings
from app.models import TiffinLog, utc_now
from app.services.dashboard_service import IST, get_package_config
from app.services.whatsapp_client import send_whatsapp_buttons


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def process_overdue_reminders(session: Session, now: Optional[datetime] = None) -> bool:
    """Auto-log 'skip' if a pending reminder has gone unanswered for >= 24 hours."""
    pkg = get_package_config(session)
    if not pkg.pending_reminder_for_date or not pkg.last_reminder_sent_at:
        return False

    current_utc = _ensure_utc(now or utc_now())
    sent_utc = _ensure_utc(pkg.last_reminder_sent_at)

    # Use 23h50m so a daily 24h cron run isn't skipped by a few seconds of jitter
    if current_utc - sent_utc < timedelta(hours=23, minutes=50):
        return False

    replied_since_reminder = session.exec(
        select(TiffinLog).where(
            TiffinLog.entry_type.in_(["veg", "nonveg", "skip"]),  # type: ignore[attr-defined]
            TiffinLog.logged_at >= sent_utc,
        )
    ).first()

    auto_skipped = False
    if not replied_since_reminder:
        slot = pkg.active_slots[-1] if pkg.active_slots else "Night"
        skip_log = TiffinLog(
            entry_type="skip",
            meal_slot=slot,
            meals_delta=0,
            notes=f"Auto-skipped ({pkg.pending_reminder_for_date} — no reply within 24h)",
            source="cron",
            logged_at=current_utc,
        )
        session.add(skip_log)
        auto_skipped = True

    pkg.pending_reminder_for_date = None
    pkg.updated_at = current_utc
    session.add(pkg)
    session.commit()
    return auto_skipped


def has_logged_today_ist(session: Session, now: Optional[datetime] = None) -> bool:
    current_ist = _ensure_utc(now or utc_now()).astimezone(IST)
    start_of_day_ist = current_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    start_utc = start_of_day_ist.astimezone(timezone.utc)

    existing = session.exec(
        select(TiffinLog).where(
            TiffinLog.entry_type.in_(["veg", "nonveg", "skip"]),  # type: ignore[attr-defined]
            TiffinLog.logged_at >= start_utc,
        )
    ).first()
    return existing is not None


async def run_daily_reminder_job(session: Session) -> dict:
    """Check 24h overdue auto-skips, then send today's 11 PM interactive reminder if unlogged."""
    auto_skipped = process_overdue_reminders(session)
    pkg = get_package_config(session)

    if has_logged_today_ist(session):
        return {
            "status": "ok",
            "auto_skipped_previous": auto_skipped,
            "reminder_sent": False,
            "reason": "Already logged today",
        }

    target_phone = settings.ALLOWED_PHONE_NUMBER or pkg.whatsapp_phone or ""
    if not target_phone:
        return {
            "status": "ok",
            "auto_skipped_previous": auto_skipped,
            "reminder_sent": False,
            "reason": "No target WhatsApp phone number configured yet",
        }

    today_ist_str = datetime.now(IST).date().isoformat()
    slot_label = pkg.active_slots[-1] if pkg.active_slots else "Night"
    body = (
        f"🌙 *TiffinTrack 11 PM Reminder*\n"
        f"Did you have your *{slot_label}* tiffin today? Tap an option below "
        f"(unanswered messages auto-mark as Skipped after 24h):"
    )
    sent = await send_whatsapp_buttons(
        target_phone,
        body,
        [("veg", "Veg"), ("nonveg", "Non-Veg"), ("skip", "Skip")],
    )

    pkg.last_reminder_sent_at = utc_now()
    pkg.pending_reminder_for_date = today_ist_str
    pkg.updated_at = utc_now()
    session.add(pkg)
    session.commit()

    return {
        "status": "ok",
        "auto_skipped_previous": auto_skipped,
        "reminder_sent": sent,
        "pending_date": today_ist_str,
    }
