from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlmodel import Session
from app.config import settings
from app.database import get_session
from app.services.reminder_service import run_daily_reminder_job

router = APIRouter(prefix="/api/cron", tags=["cron"])


@router.api_route("/daily-reminder", methods=["GET", "POST"])
async def trigger_daily_reminder(
    authorization: str = Header(default=""),
    session: Session = Depends(get_session),
) -> dict:
    if settings.CRON_SECRET:
        expected = f"Bearer {settings.CRON_SECRET}"
        if authorization != expected:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid cron secret.")
    return await run_daily_reminder_job(session)
