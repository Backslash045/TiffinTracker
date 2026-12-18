import re
from datetime import datetime
from typing import Optional
from sqlmodel import Session, select
from app.config import settings
from app.models import PackageConfig, TiffinLog, User, utc_now
from app.schemas import TiffinLogRead, WebhookActionResult
from app.services.auth_service import verify_password
from app.services.dashboard_service import (
    compute_next_payment_due,
    get_dashboard_summary,
    get_package_config,
    get_remaining_meals,
)
from app.services.reminder_service import clear_pending_slot_reminder

ALL_SLOTS = ("Morning", "Afternoon", "Night")

SLOT_ALIASES = {
    "morning": "Morning",
    "breakfast": "Morning",
    "am": "Morning",
    "afternoon": "Afternoon",
    "lunch": "Afternoon",
    "noon": "Afternoon",
    "night": "Night",
    "dinner": "Night",
    "supper": "Night",
    "pm": "Night",
}

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "all": 3}

DEFAULT_SLOT_TIMES = {
    "Morning": "09:30",
    "Afternoon": "14:00",
    "Night": "23:00",
}


def infer_meal_slot(
    explicit_slot: Optional[str],
    active_slots: list[str],
    now: Optional[datetime] = None,
) -> str:
    if explicit_slot:
        return explicit_slot
    if len(active_slots) == 1:
        return active_slots[0]

    current = now or datetime.now()
    hour_float = current.hour + current.minute / 60.0
    if hour_float < 11.5:
        candidate = "Morning"
    elif hour_float < 16.5:
        candidate = "Afternoon"
    else:
        candidate = "Night"

    if candidate in active_slots:
        return candidate
    return active_slots[0]


def _extract_slot(text: str) -> Optional[str]:
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    for token in tokens:
        if token in SLOT_ALIASES:
            return SLOT_ALIASES[token]
    return None


def _extract_all_slots(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    found = {SLOT_ALIASES[t] for t in tokens if t in SLOT_ALIASES}
    return [slot for slot in ALL_SLOTS if slot in found]


def _extract_meal_count(text: str) -> Optional[int]:
    lower = text.lower()
    digit_match = re.search(r"\b([123])\b", lower)
    if digit_match:
        return int(digit_match.group(1))
    for word, val in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\b", lower):
            return val
    return None


def parse_time_hhmm(text: str) -> Optional[str]:
    """Parse '9:30 AM', '11 pm', '23:00', '9 am', '14:15' into 'HH:MM' 24h format."""
    cleaned = text.strip().lower()
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", cleaned)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or 0)
    ampm = m.group(3)
    if minute < 0 or minute > 59:
        return None
    if ampm:
        if hour < 1 or hour > 12:
            return None
        if ampm == "am":
            hour = 0 if hour == 12 else hour
        else:
            hour = 12 if hour == 12 else hour + 12
    else:
        if hour < 0 or hour > 23:
            return None
    return f"{hour:02d}:{minute:02d}"


def _format_12h(hhmm: str) -> str:
    h, m = map(int, hhmm.split(":"))
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d} {suffix}"


def _build_package_name(slots: list[str]) -> str:
    if len(slots) == 3:
        return "Full Day (3 Meals)"
    if len(slots) == 1:
        return f"{slots[0]} Only"
    return " & ".join(slots)


def _start_reminder_times_step(session: Session, pkg: PackageConfig, slots: list[str]) -> str:
    pkg.active_slots = slots
    pkg.meals_per_day = len(slots)
    pkg.package_name = _build_package_name(slots)
    pkg.is_configured = True
    pkg.onboarding_state = "awaiting_reminder_time"
    pkg.onboarding_temp = {"slot_idx": 0}
    pkg.updated_at = utc_now()
    session.add(pkg)
    session.commit()

    first_slot = slots[0]
    default_ex = _format_12h(DEFAULT_SLOT_TIMES.get(first_slot, "23:00"))
    return (
        f"✅ Package saved: *{pkg.package_name}* ({pkg.meals_per_day} meal(s)/day: {', '.join(slots)}).\n\n"
        f"⏰ What time should I remind you for your *{first_slot}* meal?\n"
        f"Reply with a time like `{default_ex}` (or `skip` to keep default)."
    )


def _low_balance_suffix(remaining: int, threshold: int) -> str:
    if remaining <= 0:
        return "\n⚠️ Balance is empty! Please log an advance payment."
    if remaining <= threshold:
        return f"\n⚠️ Low balance: only {remaining} meal(s) left!"
    return ""


def _payment_due_suffix(payment_day: Optional[int]) -> str:
    due_str, days_left = compute_next_payment_due(payment_day)
    if due_str is None or days_left is None:
        return ""
    if days_left == 0:
        return "\n📅 Payment reminder: Your monthly tiffin payment is due *today*!"
    if days_left <= 2:
        return f"\n📅 Payment reminder: Due in {days_left} day(s) ({due_str})."
    return ""


def process_whatsapp_command(
    session: Session,
    user: Optional[User],
    raw_text: str,
) -> WebhookActionResult:
    if not user:
        return WebhookActionResult(
            status="unregistered",
            reply=(
                f"👋 You're not registered yet!\n"
                f"Please create your TiffinTrack account on the web dashboard using this WhatsApp number, "
                f"then text `hi` here:\n{settings.APP_URL}"
            ),
            remaining_meals=0,
        )

    uid = user.id  # type: ignore[assignment]
    text = raw_text.strip()
    lower = text.lower()
    pkg = get_package_config(session, uid)

    # 0A. WhatsApp Password Verification Gate
    if not user.whatsapp_verified:
        if pkg.onboarding_state != "awaiting_password":
            pkg.onboarding_state = "awaiting_password"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply=(
                    f"🔐 Welcome, *{user.name}*! For security, please reply with the *password* "
                    f"you used to register on TiffinTrack to link this WhatsApp chat."
                ),
                remaining_meals=get_remaining_meals(session, uid),
            )

        if verify_password(text, user.password_hash):
            user.whatsapp_verified = True
            session.add(user)
            if not pkg.is_configured:
                pkg.onboarding_state = "awaiting_count"
                pkg.updated_at = utc_now()
                session.add(pkg)
                session.commit()
                return WebhookActionResult(
                    status="ok",
                    reply=(
                        "✅ Password verified!\n\n"
                        "👋 Let's set up your tiffin package. How many meals a day do you get?\n"
                        "Reply with `1`, `2`, or `3` (or include slots like `1 night` or `2 morning night`)."
                    ),
                    remaining_meals=get_remaining_meals(session, uid),
                )

            pkg.onboarding_state = "none"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="✅ Password verified! You're all set. Text `veg`, `nonveg`, `skip`, `status`, or `setup`.",
                remaining_meals=get_remaining_meals(session, uid),
            )

        return WebhookActionResult(
            status="ok",
            reply="❌ Incorrect password. Please reply with your TiffinTrack account password.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    # Lock / Logout WhatsApp session
    if lower in {"lock", "logout"}:
        user.whatsapp_verified = False
        pkg.onboarding_state = "none"
        session.add(user)
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply="🔒 WhatsApp chat locked. Reply anytime and enter your password to unlock.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    # 0B. Interactive Package Onboarding / Setup
    if lower in {"setup", "package", "change package", "reconfigure"} or (
        not pkg.is_configured
        and pkg.onboarding_state == "none"
        and lower in {"hi", "hello", "hey", "start"}
    ):
        pkg.onboarding_state = "awaiting_count"
        pkg.onboarding_temp = {}
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply=(
                "👋 Let's set up your *TiffinTrack* package! How many meals a day do you get?\n"
                "Reply with `1`, `2`, or `3` (or include slots like `1 night` or `2 morning night`)."
            ),
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_count":
        if lower in {"cancel", "skip"}:
            pkg.onboarding_state = "none"
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="Setup skipped. You can text `setup` anytime.",
                remaining_meals=get_remaining_meals(session, uid),
            )

        count = _extract_meal_count(lower)
        mentioned_slots = _extract_all_slots(lower)

        if count == 3:
            reply = _start_reminder_times_step(session, pkg, list(ALL_SLOTS))
            return WebhookActionResult(status="ok", reply=reply, remaining_meals=get_remaining_meals(session, uid))

        if count in {1, 2} and len(mentioned_slots) == count:
            reply = _start_reminder_times_step(session, pkg, mentioned_slots)
            return WebhookActionResult(status="ok", reply=reply, remaining_meals=get_remaining_meals(session, uid))

        if not count and mentioned_slots:
            reply = _start_reminder_times_step(session, pkg, mentioned_slots)
            return WebhookActionResult(status="ok", reply=reply, remaining_meals=get_remaining_meals(session, uid))

        if count in {1, 2}:
            pkg.meals_per_day = count
            pkg.onboarding_state = "awaiting_slots"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            prompt = (
                "Got it — *1 meal/day*! Which slot do you get? Reply with `Morning`, `Afternoon`, or `Night`."
                if count == 1
                else "Got it — *2 meals/day*! Which 2 slots do you get? (e.g. `Morning Night` or `Afternoon Night`)"
            )
            return WebhookActionResult(status="ok", reply=prompt, remaining_meals=get_remaining_meals(session, uid))

        return WebhookActionResult(
            status="ok",
            reply="Please reply with `1`, `2`, or `3` (e.g., `1 night` or `2 morning night`), or `skip`.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_slots":
        if lower in {"cancel", "skip"}:
            pkg.onboarding_state = "none"
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="Setup skipped. You can text `setup` anytime.",
                remaining_meals=get_remaining_meals(session, uid),
            )

        mentioned_slots = _extract_all_slots(lower)
        if mentioned_slots:
            reply = _start_reminder_times_step(session, pkg, mentioned_slots)
            return WebhookActionResult(status="ok", reply=reply, remaining_meals=get_remaining_meals(session, uid))

        return WebhookActionResult(
            status="ok",
            reply="Please specify your slot(s): `Morning`, `Afternoon`, or `Night`.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_reminder_time":
        slots = pkg.active_slots
        temp = dict(pkg.onboarding_temp)
        idx = int(temp.get("slot_idx", 0))
        current_slot = slots[idx] if idx < len(slots) else slots[-1]

        if lower in {"skip", "default"}:
            hhmm = DEFAULT_SLOT_TIMES.get(current_slot, "23:00")
        else:
            hhmm = parse_time_hhmm(text)
            if not hhmm:
                return WebhookActionResult(
                    status="ok",
                    reply=f"Please enter a valid time for *{current_slot}* (e.g., `9:30 AM`, `2:00 PM`, or `11:00 PM`), or `skip`.",
                    remaining_meals=get_remaining_meals(session, uid),
                )

        times = dict(pkg.slot_reminder_times)
        times[current_slot] = hhmm
        pkg.slot_reminder_times = times

        next_idx = idx + 1
        if next_idx < len(slots):
            next_slot = slots[next_idx]
            temp["slot_idx"] = next_idx
            pkg.onboarding_temp = temp
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            default_ex = _format_12h(DEFAULT_SLOT_TIMES.get(next_slot, "23:00"))
            return WebhookActionResult(
                status="ok",
                reply=(
                    f"✅ {current_slot} reminder set to *{_format_12h(hhmm)}*.\n\n"
                    f"⏰ What time should I remind you for your *{next_slot}* meal? (e.g. `{default_ex}` or `skip`)"
                ),
                remaining_meals=get_remaining_meals(session, uid),
            )

        pkg.onboarding_state = "awaiting_payment_day"
        pkg.onboarding_temp = {}
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply=(
                f"✅ {current_slot} reminder set to *{_format_12h(hhmm)}*.\n\n"
                "📅 What day of the month is your tiffin payment due?\n"
                "Reply with a day (`1`–`31`, e.g. `5`), or `skip`."
            ),
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_payment_day":
        if lower in {"cancel", "skip", "none", "no"}:
            pkg.onboarding_state = "awaiting_prior_check"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply=(
                    "🍽️ Have you already taken any meals in your current cycle before today?\n"
                    "Reply `yes` or `no`."
                ),
                remaining_meals=get_remaining_meals(session, uid),
            )

        day_match = re.search(r"\b(\d{1,2})\b", lower)
        if day_match and 1 <= int(day_match.group(1)) <= 31:
            day_val = int(day_match.group(1))
            pkg.payment_day_of_month = day_val
            pkg.onboarding_state = "awaiting_prior_check"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            due_str, _ = compute_next_payment_due(day_val)
            return WebhookActionResult(
                status="ok",
                reply=(
                    f"✅ Payment day set to the *{day_val}* (next due: {due_str}).\n\n"
                    "🍽️ Have you already taken any meals in your current cycle before today?\n"
                    "Reply `yes` or `no`."
                ),
                remaining_meals=get_remaining_meals(session, uid),
            )

        return WebhookActionResult(
            status="ok",
            reply="Please reply with a day between `1` and `31` (e.g. `5`), or `skip`.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_prior_check":
        if lower in {"no", "n", "skip", "0", "none"}:
            pkg.onboarding_state = "none"
            pkg.onboarding_temp = {}
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply=(
                    "✅ Setup complete! You can now text `veg`, `nonveg`, `skip`, "
                    "`paid 3000 for 30 meals`, `status`, or `undo`."
                ),
                remaining_meals=get_remaining_meals(session, uid),
            )
        if lower in {"yes", "y"}:
            pkg.onboarding_state = "awaiting_prior_veg"
            pkg.onboarding_temp = {}
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="How many *Veg* meals have you already taken in this cycle? (Reply with a number, e.g. `5` or `0`)",
                remaining_meals=get_remaining_meals(session, uid),
            )
        return WebhookActionResult(
            status="ok",
            reply="Please reply `yes` or `no`.",
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_prior_veg":
        m = re.search(r"\b(\d+)\b", lower)
        if not m:
            return WebhookActionResult(
                status="ok",
                reply="Please reply with a number for *Veg* meals already taken (e.g. `5` or `0`).",
                remaining_meals=get_remaining_meals(session, uid),
            )
        temp = dict(pkg.onboarding_temp)
        temp["prior_veg"] = int(m.group(1))
        pkg.onboarding_temp = temp
        pkg.onboarding_state = "awaiting_prior_nonveg"
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply="How many *Non-Veg* meals have you already taken in this cycle? (Reply with a number, e.g. `3` or `0`)",
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_prior_nonveg":
        m = re.search(r"\b(\d+)\b", lower)
        if not m:
            return WebhookActionResult(
                status="ok",
                reply="Please reply with a number for *Non-Veg* meals already taken (e.g. `3` or `0`).",
                remaining_meals=get_remaining_meals(session, uid),
            )
        temp = dict(pkg.onboarding_temp)
        temp["prior_nonveg"] = int(m.group(1))
        pkg.onboarding_temp = temp
        pkg.onboarding_state = "awaiting_prior_advance"
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply=(
                "How many total meals were in your current advance payment? "
                "(e.g., `30`, or `skip` if you'll log it later)"
            ),
            remaining_meals=get_remaining_meals(session, uid),
        )

    if pkg.onboarding_state == "awaiting_prior_advance":
        temp = dict(pkg.onboarding_temp)
        prior_veg = int(temp.get("prior_veg", 0))
        prior_nonveg = int(temp.get("prior_nonveg", 0))
        default_slot = pkg.active_slots[0] if pkg.active_slots else "Night"

        adv_meals: Optional[int] = None
        if lower not in {"skip", "none", "no"}:
            m = re.search(r"\b(\d+)\b", lower)
            if not m:
                return WebhookActionResult(
                    status="ok",
                    reply="Please reply with total advance meals (e.g., `30`) or `skip`.",
                    remaining_meals=get_remaining_meals(session, uid),
                )
            adv_meals = int(m.group(1))

        if adv_meals and adv_meals > 0:
            session.add(
                TiffinLog(
                    user_id=uid,
                    entry_type="advance",
                    meal_slot=None,
                    meals_delta=adv_meals,
                    notes="Initial cycle advance (onboarding)",
                    source="whatsapp",
                    logged_at=utc_now(),
                )
            )
        for _ in range(prior_veg):
            session.add(
                TiffinLog(
                    user_id=uid,
                    entry_type="veg",
                    meal_slot=default_slot,
                    meals_delta=-1,
                    notes="Prior cycle meal (onboarding)",
                    source="whatsapp",
                    logged_at=utc_now(),
                )
            )
        for _ in range(prior_nonveg):
            session.add(
                TiffinLog(
                    user_id=uid,
                    entry_type="nonveg",
                    meal_slot=default_slot,
                    meals_delta=-1,
                    notes="Prior cycle meal (onboarding)",
                    source="whatsapp",
                    logged_at=utc_now(),
                )
            )

        pkg.onboarding_state = "none"
        pkg.onboarding_temp = {}
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        remaining = get_remaining_meals(session, uid)
        return WebhookActionResult(
            status="ok",
            reply=(
                f"✅ Setup complete! Recorded {prior_veg} Veg & {prior_nonveg} Non-Veg prior meals.\n"
                f"Meals remaining: *{remaining}*.\n"
                "You can now text `veg`, `nonveg`, `skip`, `paid 3000 for 30 meals`, `status`, or `undo`."
            ),
            remaining_meals=remaining,
        )

    # 1. Vacation / Pause & Continue / Resume commands
    if lower in {"vacation", "pause", "away", "holiday", "break"}:
        pkg.is_paused = True
        pkg.slot_reminders_state = {}
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply=(
                "🏖️ *Vacation Mode ON*\n"
                "Daily reminders and 24h auto-skips are paused. "
                "Text `continue` anytime when you're back!"
            ),
            remaining_meals=get_remaining_meals(session, uid),
        )

    if lower in {"continue", "resume", "back", "unpause"}:
        pkg.is_paused = False
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        remaining = get_remaining_meals(session, uid)
        return WebhookActionResult(
            status="ok",
            reply=(
                f"▶️ *Welcome back!* Vacation mode is OFF and daily reminders are active again.\n"
                f"Meals remaining: *{remaining}*."
            ),
            remaining_meals=remaining,
        )

    # 2. Help command
    if lower in {"help", "?", "commands", "hi", "hello", "hey"}:
        reply = (
            f"🍱 *TiffinTrack ({user.name})*\n"
            "• `veg` / `nonveg` — Log a meal\n"
            "• `skip` — Mark a tiffin as skipped (0 deducted)\n"
            "• `lunch nonveg` / `morning veg` — Log with specific slot\n"
            "• `paid 3000 for 30 meals` — Log advance top-up\n"
            "• `status` — Check balance, cycle stats & payment due date\n"
            "• `vacation` / `continue` — Pause or resume reminders\n"
            "• `setup` — Update meals/day, reminder times & payment date\n"
            "• `undo` — Revert the last logged entry\n"
            "• `lock` — Require password again on WhatsApp"
        )
        return WebhookActionResult(
            status="ok",
            reply=reply,
            remaining_meals=get_remaining_meals(session, uid),
        )

    # 2. Status / balance command
    if lower in {"status", "balance", "bal", "left"}:
        summary = get_dashboard_summary(session, uid)
        due_line = (
            f"\n• Next payment due: {summary.next_payment_due_date} (in {summary.days_until_payment}d)"
            if summary.next_payment_due_date is not None
            else ""
        )
        paused_line = "\n• 🏖️ Vacation Mode: *ON* (text `continue` to resume)" if pkg.is_paused else ""
        reply = (
            f"📊 *TiffinTrack Status ({user.name})*\n"
            f"• Meals remaining: *{summary.remaining_meals}* (~{summary.estimated_days_left} days)\n"
            f"• Current cycle: {summary.cycle_veg_count} Veg | {summary.cycle_nonveg_count} Non-Veg | {summary.cycle_skip_count} Skipped\n"
            f"• Package: {summary.package.package_name} ({', '.join(summary.package.active_slots)})"
            f"{due_line}"
            f"{paused_line}"
            f"{_low_balance_suffix(summary.remaining_meals, pkg.low_balance_threshold)}"
        )
        return WebhookActionResult(
            status="ok",
            reply=reply,
            remaining_meals=summary.remaining_meals,
        )

    # 3. Undo command
    if lower in {"undo", "cancel", "revert"}:
        last_entry = session.exec(
            select(TiffinLog)
            .where(TiffinLog.user_id == uid)
            .order_by(TiffinLog.logged_at.desc(), TiffinLog.id.desc())
        ).first()
        if not last_entry:
            return WebhookActionResult(
                status="ok",
                reply="Nothing to undo — your log is empty.",
                remaining_meals=0,
            )
        if last_entry.entry_type == "advance":
            desc = f"Advance (+{last_entry.meals_delta} meals)"
        elif last_entry.entry_type == "skip":
            desc = f"Skipped ({last_entry.meal_slot})"
        else:
            desc = f"{'Veg' if last_entry.entry_type == 'veg' else 'Non-Veg'} ({last_entry.meal_slot})"
        session.delete(last_entry)
        session.commit()
        remaining = get_remaining_meals(session, uid)
        return WebhookActionResult(
            status="ok",
            reply=f"↩️ Reverted last entry: {desc}. Meals remaining: {remaining}.",
            remaining_meals=remaining,
        )

    # 4. Skip / leave command
    if re.search(r"\b(?:skip|skipped|off|no\s*tiffin)\b", lower):
        explicit_slot = _extract_slot(lower)
        slot = infer_meal_slot(explicit_slot, pkg.active_slots)
        entry = TiffinLog(
            user_id=uid,
            entry_type="skip",
            meal_slot=slot,
            meals_delta=0,
            amount=None,
            notes="Marked skipped via WhatsApp",
            source="whatsapp",
            logged_at=utc_now(),
        )
        session.add(entry)
        clear_pending_slot_reminder(session, pkg, slot)
        session.commit()
        session.refresh(entry)
        remaining = get_remaining_meals(session, uid)
        return WebhookActionResult(
            status="ok",
            reply=f"⏭️ Logged: Skipped ({slot}). Meals remaining: {remaining}.",
            entry=TiffinLogRead.model_validate(entry),
            remaining_meals=remaining,
        )

    # 5. Advance payment command
    advance_match = re.search(
        r"\b(?:paid|pay|advance|topup|top-up|credited|credit|add)\b", lower
    )
    if advance_match:
        for_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:for|->|/)\s*(\d+)\s*(?:meals?|tiffins?)?", lower)
        meals_only_match = re.search(r"\b(\d+)\s*(?:meals?|tiffins?)\b", lower)
        two_nums = re.findall(r"\d+(?:\.\d+)?", lower)

        amount: Optional[float] = None
        meals_credited: Optional[int] = None

        if for_match:
            amount = float(for_match.group(1))
            meals_credited = int(for_match.group(2))
        elif meals_only_match and len(two_nums) == 1:
            meals_credited = int(meals_only_match.group(1))
        elif len(two_nums) >= 2:
            amount = float(two_nums[0])
            meals_credited = int(float(two_nums[1]))

        if meals_credited and meals_credited > 0:
            entry = TiffinLog(
                user_id=uid,
                entry_type="advance",
                meal_slot=None,
                meals_delta=meals_credited,
                amount=amount,
                notes=text,
                source="whatsapp",
                logged_at=utc_now(),
            )
            session.add(entry)
            session.commit()
            session.refresh(entry)
            remaining = get_remaining_meals(session, uid)
            amt_str = f" (₹{amount:g})" if amount is not None else ""
            reply = f"💰 Logged Advance{amt_str}: +{meals_credited} meals. Meals remaining: {remaining}."
            return WebhookActionResult(
                status="ok",
                reply=reply,
                entry=TiffinLogRead.model_validate(entry),
                remaining_meals=remaining,
            )

    # 6. Meal logging ("veg", "nonveg", "non-veg", "nv")
    is_nonveg = bool(re.search(r"\b(?:non[\s\-_]?veg|nv)\b", lower))
    is_veg = bool(re.search(r"\bveg\b", lower)) and not is_nonveg

    if is_veg or is_nonveg:
        entry_type = "nonveg" if is_nonveg else "veg"
        label = "Non-Veg" if is_nonveg else "Veg"
        explicit_slot = _extract_slot(lower)
        slot = infer_meal_slot(explicit_slot, pkg.active_slots)

        entry = TiffinLog(
            user_id=uid,
            entry_type=entry_type,
            meal_slot=slot,
            meals_delta=-1,
            amount=None,
            notes=None,
            source="whatsapp",
            logged_at=utc_now(),
        )
        session.add(entry)
        clear_pending_slot_reminder(session, pkg, slot)
        session.commit()
        session.refresh(entry)
        remaining = get_remaining_meals(session, uid)
        setup_tip = (
            "\n💡 Reply `setup` to configure your meal package."
            if not pkg.is_configured
            else ""
        )
        reply = (
            f"Logged: {label} ({slot}). Meals remaining: {remaining}."
            f"{_low_balance_suffix(remaining, pkg.low_balance_threshold)}"
            f"{_payment_due_suffix(pkg.payment_day_of_month)}"
            f"{setup_tip}"
        )
        return WebhookActionResult(
            status="ok",
            reply=reply,
            entry=TiffinLogRead.model_validate(entry),
            remaining_meals=remaining,
        )

    return WebhookActionResult(
        status="ignored",
        reply=(
            "Sorry, I didn't understand that. Try `veg`, `nonveg`, `skip`, "
            "`paid 3000 for 30 meals`, `status`, `setup`, or `undo`."
        ),
        remaining_meals=get_remaining_meals(session, uid),
    )
