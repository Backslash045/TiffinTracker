import json
from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PackageConfig(SQLModel, table=True):
    id: Optional[int] = Field(default=1, primary_key=True)
    package_name: str = Field(default="Default Package")
    active_slots_json: str = Field(default='["Morning", "Afternoon", "Night"]')
    meals_per_day: int = Field(default=3)
    low_balance_threshold: int = Field(default=3)
    payment_day_of_month: Optional[int] = Field(default=None)
    veg_price: Optional[float] = Field(default=None)
    nonveg_price: Optional[float] = Field(default=None)
    whatsapp_phone: Optional[str] = Field(default=None)
    last_reminder_sent_at: Optional[datetime] = Field(default=None)
    pending_reminder_for_date: Optional[str] = Field(default=None)
    is_configured: bool = Field(default=False)
    onboarding_state: str = Field(default="none")  # "none" | "awaiting_count" | "awaiting_slots" | "awaiting_payment_day"
    updated_at: datetime = Field(default_factory=utc_now)

    @property
    def active_slots(self) -> list[str]:
        try:
            slots = json.loads(self.active_slots_json)
            return slots if isinstance(slots, list) and slots else ["Morning", "Afternoon", "Night"]
        except Exception:
            return ["Morning", "Afternoon", "Night"]

    @active_slots.setter
    def active_slots(self, slots: list[str]) -> None:
        self.active_slots_json = json.dumps(slots)


class TiffinLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    entry_type: str = Field(index=True)  # "veg" | "nonveg" | "advance" | "skip"
    meal_slot: Optional[str] = Field(default=None, index=True)  # "Morning" | "Afternoon" | "Night" | None
    meals_delta: int  # -1 for meal, +N for advance, 0 for skip
    amount: Optional[float] = Field(default=None)
    notes: Optional[str] = Field(default=None)
    source: str = Field(default="web")  # "web" | "whatsapp" | "cron"
    logged_at: datetime = Field(default_factory=utc_now, index=True)
    created_at: datetime = Field(default_factory=utc_now)
