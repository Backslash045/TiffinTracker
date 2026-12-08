from fastapi import APIRouter, Depends
from sqlmodel import Session
from app.database import get_session
from app.models import utc_now
from app.schemas import DashboardSummary, PackageConfigRead, PackageConfigUpdate
from app.services.dashboard_service import (
    get_dashboard_summary,
    get_package_config,
    to_package_read,
)
from app.services.reminder_service import process_overdue_reminders

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardSummary)
def read_dashboard(session: Session = Depends(get_session)) -> DashboardSummary:
    process_overdue_reminders(session)
    return get_dashboard_summary(session)


@router.get("/package", response_model=PackageConfigRead)
def read_package(session: Session = Depends(get_session)) -> PackageConfigRead:
    pkg = get_package_config(session)
    return to_package_read(pkg)


@router.put("/package", response_model=PackageConfigRead)
def update_package(
    payload: PackageConfigUpdate,
    session: Session = Depends(get_session),
) -> PackageConfigRead:
    pkg = get_package_config(session)
    if payload.package_name is not None:
        pkg.package_name = payload.package_name.strip()
    if payload.active_slots is not None:
        pkg.active_slots = list(payload.active_slots)
        # Keep meals_per_day synced if caller didn't explicitly override it
        if payload.meals_per_day is None:
            pkg.meals_per_day = len(payload.active_slots)
    if payload.meals_per_day is not None:
        pkg.meals_per_day = payload.meals_per_day
    if payload.low_balance_threshold is not None:
        pkg.low_balance_threshold = payload.low_balance_threshold
    if payload.payment_day_of_month is not None:
        pkg.payment_day_of_month = payload.payment_day_of_month
    if payload.veg_price is not None:
        pkg.veg_price = payload.veg_price
    if payload.nonveg_price is not None:
        pkg.nonveg_price = payload.nonveg_price

    pkg.is_configured = True
    pkg.onboarding_state = "none"
    pkg.updated_at = utc_now()
    session.add(pkg)
    session.commit()
    session.refresh(pkg)
    return to_package_read(pkg)
