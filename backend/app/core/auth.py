"""
JWT Authentication for Trust-FL Backend
========================================
Provides:
  - login endpoint returning a JWT token
  - get_current_user FastAPI dependency to guard protected routes
  - Simple in-memory single user (configure via .env)

Environment variables (add to .env):
  JWT_SECRET_KEY=your-secret-key-here
  JWT_USERNAME=admin
  JWT_PASSWORD=trustfl2024
  JWT_EXPIRE_MINUTES=480
"""

import os
import time
import hashlib
import hmac
import base64
import json
from typing import Optional
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# ─── Configuration ────────────────────────────────────────────────────────────

SECRET_KEY   = os.environ.get("JWT_SECRET_KEY", "trust-fl-dev-secret-key-please-change-in-prod")
USERNAME     = os.environ.get("JWT_USERNAME", "admin")
PASSWORD     = os.environ.get("JWT_PASSWORD", "trustfl2024")
EXPIRE_MINS  = int(os.environ.get("JWT_EXPIRE_MINUTES", "480"))  # 8 hours

security = HTTPBearer(auto_error=False)

# ─── Minimal JWT (no external library needed) ─────────────────────────────────

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def _b64url_decode(s: str) -> bytes:
    padding = 4 - len(s) % 4
    return base64.urlsafe_b64decode(s + "=" * (padding % 4))

def create_token(username: str) -> str:
    header  = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps({
        "sub": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + EXPIRE_MINS * 60
    }).encode())
    message  = f"{header}.{payload}".encode()
    sig = hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url(sig)}"

def verify_token(token: str) -> Optional[str]:
    """Returns username if valid, None otherwise."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        message = f"{header_b64}.{payload_b64}".encode()
        expected_sig = hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload.get("sub")
    except Exception:
        return None

# ─── FastAPI dependency ────────────────────────────────────────────────────────

def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> str:
    """
    FastAPI dependency. Returns username if the Bearer token is valid.
    Raises 401 if missing or invalid.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    username = verify_token(credentials.credentials)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return username

def authenticate_user(username: str, password: str) -> Optional[str]:
    """Validates credentials. Returns username on success, None on failure."""
    if username == USERNAME and password == PASSWORD:
        return username
    return None
