"""
Authentication and Cryptographic Verification for Remote ARIA Connections.
Enforces HMAC-SHA256 signature verification and timing-attack-resistant token validation.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Tuple


def valid_secret_key(secret_key: str) -> bool:
    """Require an explicit strong secret rather than an absent or built-in default."""
    return isinstance(secret_key, str) and len(secret_key) >= 32 and bool(secret_key.strip()) and secret_key != "aria_secure_key_change_in_production"


def generate_auth_token(secret_key: str, payload: str = "") -> Tuple[str, int]:
    """Generate timestamped HMAC token."""
    if not valid_secret_key(secret_key):
        raise ValueError("Remote authentication requires an explicit strong key.")
    ts = int(time.time())
    msg = f"{payload}:{ts}".encode("utf-8")
    sig = hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{ts}:{sig}", ts


def verify_auth_token(token: str, secret_key: str, payload: str = "", max_age_seconds: int = 60) -> bool:
    """Validate token signature and expiration."""
    if not valid_secret_key(secret_key) or not isinstance(token, str) or ":" not in token:
        return False
    try:
        ts_str, sig = token.split(":", 1)
        ts = int(ts_str)
        if abs(time.time() - ts) > max_age_seconds:
            return False
        msg = f"{payload}:{ts}".encode("utf-8")
        expected_sig = hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected_sig)
    except Exception:
        return False
