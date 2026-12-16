from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlmodel import Session, select
from app.models import PackageConfig, TiffinLog, User, utc_now
from app.services.dashboard_service import IST, get_package_config
from app.services.whatsapp_client import send_whatsapp_buttons


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def clear_pending_slot_reminder(session: Session, pkg: PackageConfig, slot: Optional[str]) -> None:
    if not slot:
        return
    state = dict(pkg.slot_reminders_state)
    if slot in state:
        state.pop(slot, None)
        pkg.slot_reminders_state = state
        session.add(pkg)


def process_overdue_reminders_for_user(
    session: Session,
    user_id: int,
    now: Optional[datetime] = None,
) -> int:
    """Auto-log 'skip' for any slot whose reminder has gone unanswered for >= 24h."""
    pkg = get_package_config(session, user_id)
    state = dict(pkg.slot_reminders_state)
    if not state:
        return 0

    current_utc = _ensure_utc(now or utc_now())
    skipped_count = 0
    changed = False

    for slot, info in list(state.items()):
        sent_iso = info.get("sent_at")
        pending_date = info.get("date")
        if not sent_iso or not pending_date:
            state.pop(slot, None)
            changed = True
            continue

        sent_utc = _ensure_utc(datetime.fromisoformat(sent_iso))
        if current_utc - sent_utc < timedelta(hours=23, minutes=50):
            continue

        replied = session.exec(
            select(TiffinLog).where(
                TiffinLog.user_id == user_id,
                TiffinLog.meal_slot == slot,
                TiffinLog.entry_type.in_(["veg", "nonveg", "skip"]),  # type: ignore[attr-defined]
                TiffinLog.logged_at >= sent_utc,
            )
        ).first()

        if not replied:
            skip_log = TiffinLog(
                user_id=user_id,
                entry_type="skip",
                meal_slot=slot,
                meals_delta=0,
                notes=f"Auto-skipped ({pending_date} {slot} — no reply within 24h)",
                source="cron",
                logged_at=current_utc,
            )
            session.add(skip_log)
            skipped_count += 1

        state.pop(slot, None)
        changed = True

    if changed:
        pkg.slot_reminders_state = state
        pkg.updated_at = current_utc
        session.add(pkg)
        session.commit()
    return skipped_count


def has_logged_slot_today_ist(
    session: Session,
    user_id: int,
    slot: str,
    now: Optional[datetime] = None,
) -> bool:
    current_ist = _ensure_utc(now or utc_now()).astimezone(IST)
    start_of_day_ist = current_ist.replace(hour=0, minute=0, second=0, microsecond=0)
    start_utc = start_of_day_ist.astimezone(timezone.utc)

    existing = session.exec(
        select(TiffinLog).where(
            TiffinLog.user_id == user_id,
            TiffinLog.meal_slot == slot,
            TiffinLog.entry_type.in_(["veg", "nonveg", "skip"]),  # type: ignore[attr-defined]
            TiffinLog.logged_at >= start_utc,
        )
    ).first()
    return existing is not None


def _is_reminder_due(hhmm: str, now_ist: datetime) -> bool:
    try:
        hour_str, min_str = hhmm.split(":", 1)
        target_minutes = int(hour_str) * 60 + int(min_str)
    except Exception:
        return False
    now_minutes = now_ist.hour * 60 + now_ist.minute
    # Trigger if current IST time is within [target, target + 59 min]
    return 0 <= (now_minutes - target_minutes) < 60


def run_daily_reminder_job(session: Session, now: Optional[datetime] = None) -> dict:
    """Process 24h auto-skips and send due per-slot interactive reminders for all verified users."""
    current_utc = _ensure_utc(now or utc_now())
    current_ist = current_utc.astimezone(IST)
    today_str = current_ist.date().isoformat()

    users = session.exec(select(User).where(User.whatsapp_verified == True)).all()  # noqa: E712
    total_auto_skipped = 0
    reminders_sent = 0

    for user in users:
        uid = user.id  # type: ignore[assignment]
        total_auto_skipped += process_overdue_reminders_for_user(session, uid, current_utc)
        pkg = get_package_config(session, uid)
        if not pkg.is_configured:
            continue

        times = pkg.slot_reminder_times
        state = dict(pkg.slot_reminders_state)

        for slot in pkg.active_slots:
            hhmm = times.get(slot)
            if not hhmm or not _is_reminder_due(hhmm, current_ist):
                continue
            if state.get(slot, {}).get("date") == today_str:
                continue
            if has_logged_slot_today_ist(session, uid, slot, current_utc):
                continue

            body = (
                f"🍽️ *TiffinTrack {slot} Reminder*\n"
                f"Did you have your *{slot}* tiffin today? Tap an option below "
                f"(unanswered messages auto-mark as Skipped after 24h):"
            )
            sent, _ = send_whatsapp_buttons(
                user.phone_number,
                body,
                [
                    (f"{slot.lower()} veg", f"Veg ({slot})"),
                    (f"{slot.lower()} nonveg", f"Non-Veg ({slot})"),
                    (f"{slot.lower()} skip", f"Skip ({slot})"),
                ],
                phone_number_id=pkg.whatsapp_phone_number_id or None,
            )
            state[slot] = {"date": today_str, "sent_at": current_utc.isoformat()}
            pkg.slot_reminders_state = state
            pkg.updated_at = current_utc
            session.add(pkg)
            session.commit()
            if sent:
                reminders_sent += 1

    return {
        "status": "ok",
        "users_checked": len(users),
        "auto_skipped": total_auto_skipped,
        "reminders_sent": reminders_sent,
    }
