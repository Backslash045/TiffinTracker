from sqlalchemy import func
from sqlmodel import Session, select
from app.models import PackageConfig, TiffinLog
from app.schemas import DashboardSummary, LastAdvanceInfo, PackageConfigRead


def get_package_config(session: Session) -> PackageConfig:
    pkg = session.exec(select(PackageConfig).where(PackageConfig.id == 1)).first()
    if not pkg:
        pkg = PackageConfig(
            id=1,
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
        is_configured=pkg.is_configured,
        updated_at=pkg.updated_at,
    )


def get_remaining_meals(session: Session) -> int:
    total = session.exec(select(func.coalesce(func.sum(TiffinLog.meals_delta), 0))).one()
    return int(total or 0)


def get_last_advance(session: Session) -> TiffinLog | None:
    return session.exec(
        select(TiffinLog)
        .where(TiffinLog.entry_type == "advance")
        .order_by(TiffinLog.logged_at.desc(), TiffinLog.id.desc())
    ).first()


def get_dashboard_summary(session: Session) -> DashboardSummary:
    pkg = get_package_config(session)
    remaining_meals = get_remaining_meals(session)
    last_adv = get_last_advance(session)

    all_time_veg = int(
        session.exec(
            select(func.count(TiffinLog.id)).where(TiffinLog.entry_type == "veg")
        ).one()
        or 0
    )
    all_time_nonveg = int(
        session.exec(
            select(func.count(TiffinLog.id)).where(TiffinLog.entry_type == "nonveg")
        ).one()
        or 0
    )

    if last_adv:
        cycle_veg = int(
            session.exec(
                select(func.count(TiffinLog.id)).where(
                    TiffinLog.entry_type == "veg",
                    TiffinLog.logged_at >= last_adv.logged_at,
                )
            ).one()
            or 0
        )
        cycle_nonveg = int(
            session.exec(
                select(func.count(TiffinLog.id)).where(
                    TiffinLog.entry_type == "nonveg",
                    TiffinLog.logged_at >= last_adv.logged_at,
                )
            ).one()
            or 0
        )
    else:
        cycle_veg = all_time_veg
        cycle_nonveg = all_time_nonveg

    meals_per_day = max(pkg.meals_per_day, 1)
    estimated_days = round(remaining_meals / meals_per_day, 1) if remaining_meals > 0 else 0.0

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
        all_time_veg_count=all_time_veg,
        all_time_nonveg_count=all_time_nonveg,
        last_advance=last_advance_info,
        package=to_package_read(pkg),
    )
