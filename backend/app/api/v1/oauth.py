"""Google OAuth login flow.

Flow:
  1. Frontend → GET /auth/google/login
  2. Backend → 302 redirect to Google authorize URL
  3. User auth on Google → Google redirects to /auth/google/callback?code=xxx
  4. Backend exchanges code for access_token, fetches userinfo
  5. Find or create User → issue JWT → redirect to frontend with token in URL fragment

If GOOGLE_CLIENT_ID is not configured, /auth/google/login returns 503 with helpful message.
"""
import secrets
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, create_refresh_token
from app.models.user import User, UserRole

router = APIRouter()

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# In-memory state store (good enough for single-server demo).
# Production: use Redis or a signed cookie.
_OAUTH_STATES: set[str] = set()


def _check_google_configured() -> None:
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Google OAuth chưa được config. Admin cần set GOOGLE_CLIENT_ID + "
            "GOOGLE_CLIENT_SECRET trong .env.",
        )


@router.get("/google/login")
async def google_login(request: Request):
    """Generate OAuth state + redirect to Google."""
    _check_google_configured()

    state = secrets.token_urlsafe(32)
    _OAUTH_STATES.add(state)
    if len(_OAUTH_STATES) > 100:  # cap memory
        _OAUTH_STATES.clear()
        _OAUTH_STATES.add(state)

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "state": state,
        "prompt": "select_account",
    }
    return RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@router.get("/google/callback")
async def google_callback(
    code: Annotated[str, Query()],
    state: Annotated[str, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Exchange code for token, fetch user, create/login, redirect to frontend."""
    _check_google_configured()

    if state not in _OAUTH_STATES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid OAuth state (CSRF)")
    _OAUTH_STATES.discard(state)

    # Exchange code → tokens
    async with httpx.AsyncClient(timeout=10.0) as client:
        token_resp = await client.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
        })
        if token_resp.status_code != 200:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Google token exchange failed: {token_resp.text[:200]}")
        google_token = token_resp.json().get("access_token")
        if not google_token:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "No access_token from Google")

        # Fetch user info
        info_resp = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {google_token}"},
        )
        if info_resp.status_code != 200:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Failed to fetch Google user info")
        info = info_resp.json()

    google_id = info.get("id")
    email = info.get("email")
    name = info.get("name")
    avatar = info.get("picture")
    if not google_id or not email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google profile thiếu id hoặc email")

    # Find or create user
    user = (await db.execute(
        select(User).where(
            (User.provider_id == google_id) | (User.email == email)
        )
    )).scalar_one_or_none()

    if user is None:
        user = User(
            email=email,
            full_name=name,
            password_hash=None,
            provider="google",
            provider_id=google_id,
            avatar_url=avatar,
            role=UserRole.USER,
        )
        db.add(user)
    else:
        # Link Google to existing email account if not yet linked
        if user.provider is None:
            user.provider = "google"
            user.provider_id = google_id
        if avatar and not user.avatar_url:
            user.avatar_url = avatar
        if name and not user.full_name:
            user.full_name = name

    await db.commit()
    await db.refresh(user)

    # Issue JWTs and redirect to frontend with tokens in URL fragment
    access = create_access_token(user.id)
    refresh = create_refresh_token(user.id)

    redirect = (
        f"{settings.FRONTEND_URL}/oauth/callback"
        f"#access_token={access}&refresh_token={refresh}&email={email}"
    )
    return RedirectResponse(redirect)
