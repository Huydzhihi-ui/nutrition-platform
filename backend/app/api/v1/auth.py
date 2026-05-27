"""Auth endpoints: register, login, refresh."""
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field

from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token, create_refresh_token, decode_token,
    hash_password, verify_password,
)
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserOut

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    existing = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    try:
        data = decode_token(payload.refresh_token)
        if data.get("type") != "refresh":
            raise ValueError("not a refresh token")
        user_id = int(data["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or disabled")
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


# ============================================================================
# Forgot password / Reset password
# ============================================================================
import secrets
from datetime import datetime, timezone

from app.models.password_reset import PasswordResetToken
from app.services.email_service import send_reset_email


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ForgotPasswordOut(BaseModel):
    message: str
    dev_code: str | None = None  # only filled in dev mode (SMTP not configured)


class ResetPasswordIn(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(min_length=8, max_length=72)


@router.post("/forgot-password", response_model=ForgotPasswordOut)
async def forgot_password(payload: ForgotPasswordIn, db: Annotated[AsyncSession, Depends(get_db)]):
    """Generate a 6-digit reset code, persist + send email.

    To prevent email enumeration, response is the same whether the email exists.
    Real code only sent if user exists.
    """
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()

    dev_code: str | None = None
    if user:
        # Generate 6-digit numeric code
        code = f"{secrets.randbelow(1000000):06d}"

        # Invalidate previous unused tokens for this user
        prev = (await db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used == False,
            )
        )).scalars().all()
        for p in prev:
            p.used = True

        token = PasswordResetToken(
            user_id=user.id,
            code=code,
            expires_at=PasswordResetToken.make_expiry(minutes=15),
        )
        db.add(token)
        await db.commit()

        sent, mode = send_reset_email(user.email, code)
        if mode == "dev":
            # Return code in response for dev/demo (no real email sending)
            dev_code = code

    return ForgotPasswordOut(
        message="Nếu email tồn tại, mã sẽ được gửi tới hộp thư của bạn.",
        dev_code=dev_code,
    )


@router.post("/reset-password", response_model=UserOut)
async def reset_password(payload: ResetPasswordIn, db: Annotated[AsyncSession, Depends(get_db)]):
    """Verify reset code and set new password."""
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email hoặc mã không hợp lệ")

    token = (await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.code == payload.code,
            PasswordResetToken.used == False,
        ).order_by(PasswordResetToken.id.desc())
    )).scalar_one_or_none()

    if not token:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email hoặc mã không hợp lệ")
    if token.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mã đã hết hạn (15 phút). Yêu cầu mã mới.")

    user.password_hash = hash_password(payload.new_password)
    token.used = True
    await db.commit()
    await db.refresh(user)
    return user

