"""Supabase session checks for stockroom routes."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fastapi import Header, HTTPException, status

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"


def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


def load_dotenv(path: Path = ENV_PATH) -> None:
    _load_env_file(path)
    _load_env_file(path.parent / ".env.local")


@dataclass(frozen=True)
class Settings:
    url: str
    anon_key: str

    @property
    def configured(self) -> bool:
        return bool(self.url and self.anon_key)


@lru_cache
def get_settings() -> Settings:
    load_dotenv()
    return Settings(
        url=os.environ.get("SUPABASE_URL", "").strip().rstrip("/"),
        anon_key=os.environ.get("SUPABASE_ANON_KEY", "").strip(),
    )


class AuthBackendError(Exception):
    """Supabase could not be reached to check a session."""


def fetch_user(settings: Settings, token: str) -> dict | None:
    request = urllib.request.Request(
        f"{settings.url}/auth/v1/user",
        headers={
            "apikey": settings.anon_key,
            "Authorization": f"Bearer {token}",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            body = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        exc.close()
        return None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeError) as exc:
        raise AuthBackendError("Supabase auth could not be reached.") from exc
    if not isinstance(body, dict) or not body.get("id"):
        return None
    return body


def require_admin(authorization: str | None = Header(default=None)) -> dict:
    settings = get_settings()
    if not settings.configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase auth is not configured.",
        )
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in required.")
    try:
        user = fetch_user(settings, token.strip())
    except AuthBackendError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in required.")
    return user
