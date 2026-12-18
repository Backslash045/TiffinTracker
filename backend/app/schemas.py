from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

VALID_SLOTS = ("Morning", "Afternoon", "Night")
EntryType = Literal["veg", "nonveg", "advance", "skip"]
MealSlot = Literal["Morning", "Afternoon", "Night"]


class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    phone_number: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=4, max_length=100)


class UserLoginRequest(BaseModel):
    phone_number: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=1, max_length=100)


class UserRead(BaseModel):
    id: int
    name: str
    phone_number: str
    whatsapp_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class PackageConfigRead(BaseModel):
    package_name: str
    active_slots: list[MealSlot]
    meals_per_day: int
    low_balance_threshold: int
    payment_day_of_month: Optional[int] = None
    slot_reminder_times: dict[str, str]
    is_paused: bool = False
    is_configured: bool
    updated_at: datetime


class PackageConfigUpdate(BaseModel):
    package_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    active_slots: Optional[list[MealSlot]] = None
    meals_per_day: Optional[int] = Field(default=None, ge=1, le=3)
    low_balance_threshold: Optional[int] = Field(default=None, ge=0, le=50)
    payment_day_of_month: Optional[int] = Field(default=None, ge=1, le=31)
    slot_reminder_times: Optional[dict[str, str]] = None
    is_paused: Optional[bool] = None

    @field_validator("active_slots")
    @classmethod
    def validate_active_slots(cls, v: Optional[list[MealSlot]]) -> Optional[list[MealSlot]]:
        if v is not None and len(v) == 0:
            raise ValueError("At least one active meal slot must be selected.")
        if v is not None:
            ordered = [slot for slot in VALID_SLOTS if slot in v]
            return ordered  # type: ignore[return-value]
        return v


class TiffinLogCreate(BaseModel):
    entry_type: EntryType
    meal_slot: Optional[MealSlot] = None
    meals_credited: Optional[int] = Field(default=None, ge=1, le=500)
    amount: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=250)
    source: Literal["web", "whatsapp", "cron"] = "web"
    logged_at: Optional[datetime] = None


class TiffinLogUpdate(BaseModel):
    entry_type: Optional[EntryType] = None
    meal_slot: Optional[MealSlot] = None
    meals_delta: Optional[int] = None
    amount: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=250)
    logged_at: Optional[datetime] = None


class TiffinLogRead(BaseModel):
    id: int
    entry_type: str
    meal_slot: Optional[str]
    meals_delta: int
    amount: Optional[float]
    notes: Optional[str]
    source: str
    logged_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class LastAdvanceInfo(BaseModel):
    id: int
    logged_at: datetime
    amount: Optional[float]
    meals_credited: int
    notes: Optional[str]


class DashboardSummary(BaseModel):
    remaining_meals: int
    is_low_balance: bool
    low_balance_threshold: int
    estimated_days_left: float
    cycle_veg_count: int
    cycle_nonveg_count: int
    cycle_skip_count: int
    all_time_veg_count: int
    all_time_nonveg_count: int
    all_time_skip_count: int
    next_payment_due_date: Optional[str]
    days_until_payment: Optional[int]
    last_advance: Optional[LastAdvanceInfo]
    package: PackageConfigRead


class WebhookSimulateRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    sender: str = "local-test"


class WebhookActionResult(BaseModel):
    status: str
    reply: str
    whatsapp_sent: bool = False
    whatsapp_error: Optional[str] = None
    entry: Optional[TiffinLogRead] = None
    remaining_meals: int
