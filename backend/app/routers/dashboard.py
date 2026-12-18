from fastapi import APIRouter, Depends
from sqlmodel import Session
from app.database import get_session
from app.models import User, utc_now
from app.schemas import DashboardSummary, PackageConfigRead, PackageConfigUpdate
from app.services.auth_service import get_current_user
from app.services.dashboard_service import (
    get_dashboard_summary,
    get_package_config,
    to_package_read,
)
from app.services.reminder_service import process_overdue_reminders_for_user

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardSummary)
def read_dashboard(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> DashboardSummary:
    uid = current_user.id  # type: ignore[assignment]
    process_overdue_reminders_for_user(session, uid)
    return get_dashboard_summary(session, uid)


@router.get("/package", response_model=PackageConfigRead)
def read_package(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> PackageConfigRead:
    pkg = get_package_config(session, current_user.id)  # type: ignore[arg-type]
    return to_package_read(pkg)


@router.put("/package", response_model=PackageConfigRead)
def update_package(
    payload: PackageConfigUpdate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> PackageConfigRead:
    pkg = get_package_config(session, current_user.id)  # type: ignore[arg-type]
    if payload.package_name is not None:
        pkg.package_name = payload.package_name.strip()
    if payload.active_slots is not None:
        pkg.active_slots = list(payload.active_slots)
        if payload.meals_per_day is None:
            pkg.meals_per_day = len(payload.active_slots)
    if payload.meals_per_day is not None:
        pkg.meals_per_day = payload.meals_per_day
    if payload.low_balance_threshold is not None:
        pkg.low_balance_threshold = payload.low_balance_threshold
    if payload.payment_day_of_month is not None:
        pkg.payment_day_of_month = payload.payment_day_of_month
    if payload.slot_reminder_times is not None:
        times = dict(pkg.slot_reminder_times)
        times.update(payload.slot_reminder_times)
        pkg.slot_reminder_times = times
    if payload.is_paused is not None:
        pkg.is_paused = payload.is_paused
        if payload.is_paused:
            pkg.slot_reminders_state = {}

    pkg.is_configured = True
    pkg.onboarding_state = "none"
    pkg.updated_at = utc_now()
    session.add(pkg)
    session.commit()
    session.refresh(pkg)
    return to_package_read(pkg)
