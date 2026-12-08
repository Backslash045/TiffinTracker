from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session
from app.database import get_session
from app.models import PackageConfig, User
from app.schemas import (
    AuthTokenResponse,
    UserLoginRequest,
    UserRead,
    UserRegisterRequest,
)
from app.services.auth_service import (
    create_access_token,
    find_user_by_phone,
    get_current_user,
    hash_password,
    normalize_phone,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    session: Session = Depends(get_session),
) -> AuthTokenResponse:
    phone = normalize_phone(payload.phone_number)
    if len(phone) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please enter a valid phone number with country code (e.g. 9198XXXXXXXX).",
        )

    existing = find_user_by_phone(session, phone)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    user = User(
        name=payload.name.strip(),
        phone_number=phone,
        password_hash=hash_password(payload.password),
        whatsapp_verified=False,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    pkg = PackageConfig(
        user_id=user.id,  # type: ignore[arg-type]
        package_name="Default Package",
        active_slots_json='["Morning", "Afternoon", "Night"]',
        meals_per_day=3,
        low_balance_threshold=3,
        is_configured=False,
        onboarding_state="none",
    )
    session.add(pkg)
    session.commit()

    token = create_access_token(user.id)  # type: ignore[arg-type]
    return AuthTokenResponse(access_token=token, user=UserRead.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: UserLoginRequest,
    session: Session = Depends(get_session),
) -> AuthTokenResponse:
    user = find_user_by_phone(session, payload.phone_number)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone number or password.",
        )
    token = create_access_token(user.id)  # type: ignore[arg-type]
    return AuthTokenResponse(access_token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)
