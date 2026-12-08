import re
from datetime import datetime
from typing import Optional
from sqlmodel import Session, select
from app.models import PackageConfig, TiffinLog, utc_now
from app.schemas import TiffinLogRead, WebhookActionResult
from app.services.dashboard_service import (
    compute_next_payment_due,
    get_dashboard_summary,
    get_package_config,
    get_remaining_meals,
)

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


def _build_package_name(slots: list[str]) -> str:
    if len(slots) == 3:
        return "Full Day (3 Meals)"
    if len(slots) == 1:
        return f"{slots[0]} Only"
    return " & ".join(slots)


def _save_slots_and_ask_payment_day(
    session: Session,
    pkg: PackageConfig,
    slots: list[str],
) -> str:
    pkg.active_slots = slots
    pkg.meals_per_day = len(slots)
    pkg.package_name = _build_package_name(slots)
    pkg.is_configured = True
    pkg.onboarding_state = "awaiting_payment_day"
    pkg.updated_at = utc_now()
    session.add(pkg)
    session.commit()
    return (
        f"✅ Package saved: *{pkg.package_name}* ({pkg.meals_per_day} meal(s)/day: {', '.join(slots)}).\n\n"
        "📅 *One last question:* What day of the month is your tiffin payment due?\n"
        "Reply with a day (`1`–`31`, e.g. `5`), or `skip`."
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


def process_whatsapp_command(session: Session, raw_text: str) -> WebhookActionResult:
    text = raw_text.strip()
    lower = text.lower()
    pkg = get_package_config(session)

    # 0. Interactive Package Onboarding / Setup
    if lower in {"setup", "package", "change package", "reconfigure"} or (
        not pkg.is_configured
        and pkg.onboarding_state == "none"
        and lower in {"hi", "hello", "hey", "start"}
    ):
        pkg.onboarding_state = "awaiting_count"
        pkg.updated_at = utc_now()
        session.add(pkg)
        session.commit()
        return WebhookActionResult(
            status="ok",
            reply=(
                "👋 Welcome to *TiffinTrack*! How many meals a day do you get in your tiffin package?\n"
                "Reply with `1`, `2`, or `3` (or include slots like `1 night` or `2 morning night`)."
            ),
            remaining_meals=get_remaining_meals(session),
        )

    if pkg.onboarding_state == "awaiting_count":
        if lower in {"cancel", "skip"}:
            pkg.onboarding_state = "none"
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="Setup skipped. You can text `setup` anytime to configure your package.",
                remaining_meals=get_remaining_meals(session),
            )

        count = _extract_meal_count(lower)
        mentioned_slots = _extract_all_slots(lower)

        if count == 3:
            reply = _save_slots_and_ask_payment_day(session, pkg, list(ALL_SLOTS))
            return WebhookActionResult(
                status="ok",
                reply=reply,
                remaining_meals=get_remaining_meals(session),
            )

        if count in {1, 2} and len(mentioned_slots) == count:
            reply = _save_slots_and_ask_payment_day(session, pkg, mentioned_slots)
            return WebhookActionResult(
                status="ok",
                reply=reply,
                remaining_meals=get_remaining_meals(session),
            )

        if not count and mentioned_slots:
            reply = _save_slots_and_ask_payment_day(session, pkg, mentioned_slots)
            return WebhookActionResult(
                status="ok",
                reply=reply,
                remaining_meals=get_remaining_meals(session),
            )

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
            return WebhookActionResult(
                status="ok",
                reply=prompt,
                remaining_meals=get_remaining_meals(session),
            )

        return WebhookActionResult(
            status="ok",
            reply="Please reply with `1`, `2`, or `3` (e.g., `1 night` or `2 morning night`), or `skip`.",
            remaining_meals=get_remaining_meals(session),
        )

    if pkg.onboarding_state == "awaiting_slots":
        if lower in {"cancel", "skip"}:
            pkg.onboarding_state = "none"
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply="Setup skipped. You can text `setup` anytime to configure your package.",
                remaining_meals=get_remaining_meals(session),
            )

        mentioned_slots = _extract_all_slots(lower)
        if mentioned_slots:
            reply = _save_slots_and_ask_payment_day(session, pkg, mentioned_slots)
            return WebhookActionResult(
                status="ok",
                reply=reply,
                remaining_meals=get_remaining_meals(session),
            )

        return WebhookActionResult(
            status="ok",
            reply="Please specify your slot(s): `Morning`, `Afternoon`, or `Night` (e.g., `Night` or `Morning Night`).",
            remaining_meals=get_remaining_meals(session),
        )

    if pkg.onboarding_state == "awaiting_payment_day":
        if lower in {"cancel", "skip", "none", "no"}:
            pkg.onboarding_state = "none"
            pkg.updated_at = utc_now()
            session.add(pkg)
            session.commit()
            return WebhookActionResult(
                status="ok",
                reply=(
                    "✅ Setup complete! You can now text `veg`, `nonveg`, `skip`, "
                    "`paid 3000 for 30 meals`, `status`, or `undo`."
                ),
                remaining_meals=get_remaining_meals(session),
            )

        day_match = re.search(r"\b(\d{1,2})\b", lower)
        if day_match:
            day_val = int(day_match.group(1))
            if 1 <= day_val <= 31:
                pkg.payment_day_of_month = day_val
                pkg.onboarding_state = "none"
                pkg.updated_at = utc_now()
                session.add(pkg)
                session.commit()
                due_str, _ = compute_next_payment_due(day_val)
                return WebhookActionResult(
                    status="ok",
                    reply=(
                        f"✅ Monthly payment day set to the *{day_val}* of each month (next due: {due_str}).\n"
                        "You can now text `veg`, `nonveg`, `skip`, `paid 3000 for 30 meals`, `status`, or `undo`."
                    ),
                    remaining_meals=get_remaining_meals(session),
                )

        return WebhookActionResult(
            status="ok",
            reply="Please reply with a day between `1` and `31` (e.g. `5`), or `skip`.",
            remaining_meals=get_remaining_meals(session),
        )

    # 1. Help command
    if lower in {"help", "?", "commands", "hi", "hello", "hey"}:
        reply = (
            "🍱 *TiffinTrack Commands*\n"
            "• `veg` / `nonveg` — Log a meal\n"
            "• `skip` — Mark today's tiffin as skipped (0 deducted)\n"
            "• `lunch nonveg` / `morning veg` — Log with specific slot\n"
            "• `paid 3000 for 30 meals` — Log advance top-up\n"
            "• `status` — Check balance, cycle stats & payment due date\n"
            "• `setup` — Update meals/day & monthly payment date\n"
            "• `undo` — Revert the last logged entry"
        )
        return WebhookActionResult(
            status="ok",
            reply=reply,
            remaining_meals=get_remaining_meals(session),
        )

    # 2. Status / balance command
    if lower in {"status", "balance", "bal", "left"}:
        summary = get_dashboard_summary(session)
        due_line = (
            f"\n• Next payment due: {summary.next_payment_due_date} (in {summary.days_until_payment}d)"
            if summary.next_payment_due_date is not None
            else ""
        )
        spend_line = (
            f" | Spend: ₹{summary.cycle_spend:g}"
            if summary.cycle_spend is not None
            else ""
        )
        reply = (
            f"📊 *TiffinTrack Status*\n"
            f"• Meals remaining: *{summary.remaining_meals}* (~{summary.estimated_days_left} days)\n"
            f"• Current cycle: {summary.cycle_veg_count} Veg | {summary.cycle_nonveg_count} Non-Veg | {summary.cycle_skip_count} Skipped{spend_line}\n"
            f"• Package: {summary.package.package_name} ({', '.join(summary.package.active_slots)})"
            f"{due_line}"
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
            select(TiffinLog).order_by(TiffinLog.logged_at.desc(), TiffinLog.id.desc())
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
        remaining = get_remaining_meals(session)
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
            entry_type="skip",
            meal_slot=slot,
            meals_delta=0,
            amount=None,
            notes="Marked skipped via WhatsApp",
            source="whatsapp",
            logged_at=utc_now(),
        )
        session.add(entry)
        if pkg.pending_reminder_for_date:
            pkg.pending_reminder_for_date = None
            session.add(pkg)
        session.commit()
        session.refresh(entry)
        remaining = get_remaining_meals(session)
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
            remaining = get_remaining_meals(session)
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
            entry_type=entry_type,
            meal_slot=slot,
            meals_delta=-1,
            amount=None,
            notes=None,
            source="whatsapp",
            logged_at=utc_now(),
        )
        session.add(entry)
        if pkg.pending_reminder_for_date:
            pkg.pending_reminder_for_date = None
            session.add(pkg)
        session.commit()
        session.refresh(entry)
        remaining = get_remaining_meals(session)
        setup_tip = (
            "\n💡 Reply `setup` to set how many meals/day you get."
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
        remaining_meals=get_remaining_meals(session),
    )
