import json
from datetime import datetime, timezone
from typing import Any, Optional
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    phone_number: str = Field(unique=True, index=True)
    password_hash: str
    whatsapp_verified: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utc_now)


class PackageConfig(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    package_name: str = Field(default="Default Package")
    active_slots_json: str = Field(default='["Morning", "Afternoon", "Night"]')
    meals_per_day: int = Field(default=3)
    low_balance_threshold: int = Field(default=3)
    payment_day_of_month: Optional[int] = Field(default=None)
    slot_reminder_times_json: str = Field(
        default='{"Morning": "09:30", "Afternoon": "14:00", "Night": "23:00"}'
    )
    slot_reminders_state_json: str = Field(default="{}")
    onboarding_temp_json: str = Field(default="{}")
    whatsapp_phone_number_id: Optional[str] = Field(default=None)
    is_paused: bool = Field(default=False)
    is_configured: bool = Field(default=False)
    onboarding_state: str = Field(default="none")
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

    @property
    def slot_reminder_times(self) -> dict[str, str]:
        try:
            data = json.loads(self.slot_reminder_times_json)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @slot_reminder_times.setter
    def slot_reminder_times(self, data: dict[str, str]) -> None:
        self.slot_reminder_times_json = json.dumps(data)

    @property
    def slot_reminders_state(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads(self.slot_reminders_state_json)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @slot_reminders_state.setter
    def slot_reminders_state(self, data: dict[str, dict[str, Any]]) -> None:
        self.slot_reminders_state_json = json.dumps(data)

    @property
    def onboarding_temp(self) -> dict[str, Any]:
        try:
            data = json.loads(self.onboarding_temp_json)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @onboarding_temp.setter
    def onboarding_temp(self, data: dict[str, Any]) -> None:
        self.onboarding_temp_json = json.dumps(data)


class TiffinLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    entry_type: str = Field(index=True)  # "veg" | "nonveg" | "advance" | "skip"
    meal_slot: Optional[str] = Field(default=None, index=True)  # "Morning" | "Afternoon" | "Night" | None
    meals_delta: int  # -1 for meal, +N for advance, 0 for skip
    amount: Optional[float] = Field(default=None)
    notes: Optional[str] = Field(default=None)
    source: str = Field(default="web")  # "web" | "whatsapp" | "cron"
    logged_at: datetime = Field(default_factory=utc_now, index=True)
    created_at: datetime = Field(default_factory=utc_now)
