from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select
from app.database import get_session
from app.models import TiffinLog, User, utc_now
from app.schemas import TiffinLogCreate, TiffinLogRead, TiffinLogUpdate
from app.services.auth_service import get_current_user
from app.services.dashboard_service import get_last_advance, get_package_config
from app.services.reminder_service import clear_pending_slot_reminder
from app.services.whatsapp_parser import infer_meal_slot

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("", response_model=list[TiffinLogRead])
def list_logs(
    entry_type: Optional[str] = Query(default=None),
    meal_slot: Optional[str] = Query(default=None),
    scope: str = Query(default="all", pattern="^(all|cycle)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[TiffinLogRead]:
    uid = current_user.id  # type: ignore[assignment]
    stmt = select(TiffinLog).where(TiffinLog.user_id == uid)
    if entry_type in {"veg", "nonveg", "advance", "skip"}:
        stmt = stmt.where(TiffinLog.entry_type == entry_type)
    if meal_slot in {"Morning", "Afternoon", "Night"}:
        stmt = stmt.where(TiffinLog.meal_slot == meal_slot)
    if scope == "cycle":
        last_adv = get_last_advance(session, uid)
        if last_adv:
            stmt = stmt.where(TiffinLog.logged_at >= last_adv.logged_at)

    stmt = stmt.order_by(TiffinLog.logged_at.desc(), TiffinLog.id.desc()).offset(offset).limit(limit)
    rows = session.exec(stmt).all()
    return [TiffinLogRead.model_validate(r) for r in rows]


@router.post("", response_model=TiffinLogRead, status_code=status.HTTP_201_CREATED)
def create_log(
    payload: TiffinLogCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TiffinLogRead:
    uid = current_user.id  # type: ignore[assignment]
    pkg = get_package_config(session, uid)
    if payload.entry_type == "advance":
        if not payload.meals_credited or payload.meals_credited <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="meals_credited is required and must be > 0 for advance entries.",
            )
        meals_delta = payload.meals_credited
        meal_slot = None
    elif payload.entry_type == "skip":
        meals_delta = 0
        meal_slot = infer_meal_slot(payload.meal_slot, pkg.active_slots)
    else:
        meals_delta = -1
        meal_slot = infer_meal_slot(payload.meal_slot, pkg.active_slots)

    entry = TiffinLog(
        user_id=uid,
        entry_type=payload.entry_type,
        meal_slot=meal_slot,
        meals_delta=meals_delta,
        amount=payload.amount if payload.entry_type == "advance" else None,
        notes=payload.notes.strip() if payload.notes else None,
        source=payload.source,
        logged_at=payload.logged_at or utc_now(),
    )
    session.add(entry)
    if payload.entry_type in {"veg", "nonveg", "skip"}:
        clear_pending_slot_reminder(session, pkg, meal_slot)
    session.commit()
    session.refresh(entry)
    return TiffinLogRead.model_validate(entry)


@router.patch("/{log_id}", response_model=TiffinLogRead)
def update_log(
    log_id: int,
    payload: TiffinLogUpdate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TiffinLogRead:
    uid = current_user.id  # type: ignore[assignment]
    entry = session.get(TiffinLog, log_id)
    if not entry or entry.user_id != uid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log entry not found.")

    if payload.entry_type is not None:
        entry.entry_type = payload.entry_type
        if entry.entry_type == "advance":
            entry.meal_slot = None
            if entry.meals_delta < 0:
                entry.meals_delta = abs(entry.meals_delta)
        elif entry.entry_type == "skip":
            entry.meals_delta = 0
            entry.amount = None
            if not entry.meal_slot:
                pkg = get_package_config(session, uid)
                entry.meal_slot = infer_meal_slot(None, pkg.active_slots)
        else:
            entry.meals_delta = -1
            entry.amount = None
            if not entry.meal_slot:
                pkg = get_package_config(session, uid)
                entry.meal_slot = infer_meal_slot(None, pkg.active_slots)

    if payload.meal_slot is not None and entry.entry_type != "advance":
        entry.meal_slot = payload.meal_slot
    if payload.meals_delta is not None:
        entry.meals_delta = payload.meals_delta
    if payload.amount is not None and entry.entry_type == "advance":
        entry.amount = payload.amount
    if payload.notes is not None:
        entry.notes = payload.notes.strip() or None
    if payload.logged_at is not None:
        entry.logged_at = payload.logged_at

    session.add(entry)
    session.commit()
    session.refresh(entry)
    return TiffinLogRead.model_validate(entry)


@router.delete("/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_log(
    log_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    entry = session.get(TiffinLog, log_id)
    if not entry or entry.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log entry not found.")
    session.delete(entry)
    session.commit()
