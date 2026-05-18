"""Luma DealFlow — Simple cookie-based Authentication & RBAC
Uses signed cookies (itsdangerous) instead of SessionMiddleware for reliability.
Roles: admin (full access), editor (read/write/create, no delete).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from itsdangerous import URLSafeTimedSerializer, BadSignature

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

AUTH_ROLES = {"admin", "editor", "viewer"}
ADMIN_ONLY_METHODS = {"DELETE"}
COOKIE_NAME = "luma_auth"
COOKIE_MAX_AGE = 86400 * 7  # 7 days

# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# User store
# ---------------------------------------------------------------------------


def _users_json_path() -> str:
    return os.path.join(os.path.dirname(__file__), "users.json")


def _load_all_users() -> Dict[str, Dict[str, Any]]:
    path = _users_json_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def get_user(user_id: str) -> Optional[Dict[str, Any]]:
    users = _load_all_users()
    return users.get(user_id)


def authenticate(user_id: str, password: str) -> Optional[Dict[str, Any]]:
    user = get_user(user_id)
    if not user:
        return None
    if verify_password(password, user.get("password_hash", "")):
        return user
    return None


# ---------------------------------------------------------------------------
# Cookie signer
# ---------------------------------------------------------------------------


def _get_serializer() -> URLSafeTimedSerializer:
    key = get_settings().session_secret_key or "fallback-secret-key"
    return URLSafeTimedSerializer(key)


def set_auth_cookie(response: Response, user_id: str) -> None:
    """Set a signed cookie with the user ID."""
    serializer = _get_serializer()
    token = serializer.dumps(user_id)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=COOKIE_MAX_AGE,
        path="/",
        httponly=True,
        secure=False,  # localhost is HTTP
    )
    logger.info("[AUTH] Cookie set for user: %s", user_id)


def clear_auth_cookie(response: Response) -> None:
    """Clear the auth cookie."""
    response.delete_cookie(key=COOKIE_NAME, path="/")
    logger.info("[AUTH] Cookie cleared")


def read_auth_cookie(request: Request) -> Optional[str]:
    """Read and verify the signed cookie. Returns user_id or None."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        serializer = _get_serializer()
        user_id = serializer.loads(token, max_age=COOKIE_MAX_AGE)
        return user_id
    except BadSignature:
        logger.warning("[AUTH] Invalid cookie signature")
        return None
    except Exception as exc:
        logger.warning("[AUTH] Cookie decode error: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Request helpers
# ---------------------------------------------------------------------------


def _is_auth_enabled() -> bool:
    settings = get_settings()
    return settings.is_auth_configured


def get_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """Extract current user from signed cookie."""
    if not _is_auth_enabled():
        return None

    user_id = read_auth_cookie(request)
    if not user_id:
        return None

    user = get_user(user_id)
    if not user:
        logger.warning("[AUTH] Cookie user_id '%s' not found", user_id)
        return None

    return {
        "user_id": user_id,
        "name": user.get("name", user_id),
        "access_role": user.get("access_role", "editor"),
        "email": user.get("email", ""),
    }


def redirect_to_login(request: Request) -> bool:
    """Check if request should redirect to login."""
    if not _is_auth_enabled():
        return False
    return read_auth_cookie(request) is None


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------


class AuthGuard:
    """FastAPI dependency for API routes. Raises HTTPException on failure."""

    def __init__(self, allowed_roles: Optional[set] = None) -> None:
        self.allowed_roles: set = allowed_roles or AUTH_ROLES

    async def __call__(self, request: Request) -> Dict[str, Any]:
        if not _is_auth_enabled():
            return {"user_id": "anonymous", "name": "Anonymous", "access_role": "admin"}

        user = get_current_user(request)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated",
            )

        if user["access_role"] not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        if request.method in ADMIN_ONLY_METHODS and user["access_role"] != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required",
            )

        return user


require_auth = AuthGuard()
require_admin = AuthGuard({"admin"})
require_editor_or_admin = AuthGuard({"admin", "editor"})
