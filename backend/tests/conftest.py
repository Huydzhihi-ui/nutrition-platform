"""Shared pytest fixtures."""
import os
import asyncio
from typing import AsyncIterator

import httpx
import pytest


# Default: backend running in docker exposes port 8000 on host
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


@pytest.fixture(scope="session")
def event_loop():
    """Reuse a single event loop across the whole session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def http_client() -> AsyncIterator[httpx.AsyncClient]:
    """httpx async client pointing at the running backend."""
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=30.0) as c:
        yield c


@pytest.fixture
async def auth_token(http_client: httpx.AsyncClient) -> str:
    """Login as catherine + return a fresh access token.

    Pre-condition: user catherine@test.com with password 12345678 exists.
    The Layer 2 verification scripts ensure this.
    """
    r = await http_client.post("/api/v1/auth/login", json={
        "email": "catherine@test.com",
        "password": "12345678",
    })
    r.raise_for_status()
    return r.json()["access_token"]


@pytest.fixture
def auth_headers(auth_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth_token}"}
