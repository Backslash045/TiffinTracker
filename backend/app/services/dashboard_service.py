import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from sqlalchemy import func
from sqlmodel import Session, select
from app.models import PackageConfig, TiffinLog
from app.schemas import DashboardSummary, LastAdvanceInfo, PackageConfigRead

IST = timezone(timedelta(hours=5, minutes=30))


def get_package_config(session: Session, user_id: int) -> PackageConfig:
    pkg = session.exec(select(PackageConfig).where(PackageConfig.user_id == user_id)).first()
    if not pkg:
        pkg = PackageConfig(
            user_id=user_id,
            package_name="Default Package",
            active_slots_json='["Morning", "Afternoon", "Night"]',
            meals_per_day=3,
            low_balance_threshold=3,
            is_configured=False,
            onboarding_state="none",
        )
        session.add(pkg)
        session.commit()
        session.refresh(pkg)
    return pkg


def to_package_read(pkg: PackageConfig) -> PackageConfigRead:
    return PackageConfigRead(
        package_name=pkg.package_name,
        active_slots=pkg.active_slots,  # type: ignore[arg-type]
        meals_per_day=pkg.meals_per_day,
        low_balance_threshold=pkg.low_balance_threshold,
        payment_day_of_month=pkg.payment_day_of_month,
        slot_reminder_times=pkg.slot_reminder_times,
        is_paused=bool(pkg.is_paused),
        is_configured=pkg.is_configured,
        updated_at=pkg.updated_at,
    )


def get_remaining_meals(session: Session, user_id: int) -> int:
    total = session.exec(
        select(func.coalesce(func.sum(TiffinLog.meals_delta), 0)).where(TiffinLog.user_id == user_id)
    ).one()
    return int(total or 0)


def get_last_advance(session: Session, user_id: int) -> Optional[TiffinLog]:
    return session.exec(
        select(TiffinLog)
        .where(TiffinLog.user_id == user_id, TiffinLog.entry_type == "advance")
        .order_by(TiffinLog.logged_at.desc(), TiffinLog.id.desc())
    ).first()


def compute_next_payment_due(
    payment_day: Optional[int],
    today_ist: Optional[date] = None,
) -> tuple[Optional[str], Optional[int]]:
    if not payment_day or payment_day < 1 or payment_day > 31:
        return None, None
    today = today_ist or datetime.now(IST).date()
    last_day_this_month = calendar.monthrange(today.year, today.month)[1]
    target_this_month = date(today.year, today.month, min(payment_day, last_day_this_month))
    if target_this_month >= today:
        due = target_this_month
    else:
        next_month = today.month + 1 if today.month < 12 else 1
        next_year = today.year if today.month < 12 else today.year + 1
        last_day_next = calendar.monthrange(next_year, next_month)[1]
        due = date(next_year, next_month, min(payment_day, last_day_next))
    return due.isoformat(), (due - today).days


def _count_type(
    session: Session,
    user_id: int,
    entry_type: str,
    since: Optional[datetime] = None,
) -> int:
    stmt = select(func.count(TiffinLog.id)).where(
        TiffinLog.user_id == user_id,
        TiffinLog.entry_type == entry_type,
    )
    if since is not None:
        stmt = stmt.where(TiffinLog.logged_at >= since)
    return int(session.exec(stmt).one() or 0)


def get_dashboard_summary(session: Session, user_id: int) -> DashboardSummary:
    pkg = get_package_config(session, user_id)
    remaining_meals = get_remaining_meals(session, user_id)
    last_adv = get_last_advance(session, user_id)

    all_time_veg = _count_type(session, user_id, "veg")
    all_time_nonveg = _count_type(session, user_id, "nonveg")
    all_time_skip = _count_type(session, user_id, "skip")

    since = last_adv.logged_at if last_adv else None
    cycle_veg = _count_type(session, user_id, "veg", since)
    cycle_nonveg = _count_type(session, user_id, "nonveg", since)
    cycle_skip = _count_type(session, user_id, "skip", since)

    meals_per_day = max(pkg.meals_per_day, 1)
    estimated_days = round(remaining_meals / meals_per_day, 1) if remaining_meals > 0 else 0.0
    next_due_str, days_until_payment = compute_next_payment_due(pkg.payment_day_of_month)

    last_advance_info = (
        LastAdvanceInfo(
            id=last_adv.id,  # type: ignore[arg-type]
            logged_at=last_adv.logged_at,
            amount=last_adv.amount,
            meals_credited=last_adv.meals_delta,
            notes=last_adv.notes,
        )
        if last_adv
        else None
    )

    return DashboardSummary(
        remaining_meals=remaining_meals,
        is_low_balance=remaining_meals <= pkg.low_balance_threshold,
        low_balance_threshold=pkg.low_balance_threshold,
        estimated_days_left=estimated_days,
        cycle_veg_count=cycle_veg,
        cycle_nonveg_count=cycle_nonveg,
        cycle_skip_count=cycle_skip,
        all_time_veg_count=all_time_veg,
        all_time_nonveg_count=all_time_nonveg,
        all_time_skip_count=all_time_skip,
        next_payment_due_date=next_due_str,
        days_until_payment=days_until_payment,
        last_advance=last_advance_info,
        package=to_package_read(pkg),
    )
