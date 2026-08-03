import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from typing import Any, Dict


JWT_SECRET = os.getenv("JWT_SECRET", "zappora-dev-secret")
ACCESS_TTL_SECONDS = 60 * 60
REFRESH_TTL_SECONDS = 60 * 60 * 24 * 30


def _now() -> int:
    return int(time.time())


def _encode_jwt(payload: Dict[str, Any], ttl_seconds: int) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    body = {**payload, "iat": _now(), "exp": _now() + ttl_seconds}
    encoded_header = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip("=")
    encoded_body = base64.urlsafe_b64encode(json.dumps(body).encode()).decode().rstrip("=")
    signing_input = f"{encoded_header}.{encoded_body}".encode()
    signature = hmac.new(JWT_SECRET.encode(), signing_input, hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{encoded_header}.{encoded_body}.{encoded_signature}"


def _ensure_required(payload: Dict[str, Any], required_fields) -> None:
    missing = [field for field in required_fields if not payload.get(field)]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")


def create_session(payload: Dict[str, Any]) -> Dict[str, Any]:
    provider = payload.get("provider", "email")
    email = str(payload.get("email", "")).strip().lower()
    _ensure_required({"email": email}, ["email"])

    user_id = payload.get("user_id") or f"user_{uuid.uuid4().hex[:12]}"
    user = {
        "id": user_id,
        "name": payload.get("name") or email.split("@")[0],
        "email": email,
        "provider": provider,
        "emailVerified": provider != "email",
        "roles": ["owner"],
    }

    access_token = _encode_jwt(
        {"sub": user_id, "email": email, "provider": provider, "scope": "workspace:write deployment:write"},
        ACCESS_TTL_SECONDS,
    )
    refresh_token = _encode_jwt(
        {"sub": user_id, "email": email, "provider": provider, "scope": "session:refresh"},
        REFRESH_TTL_SECONDS,
    )

    verification = None
    if provider == "email":
        verification = {
            "required": True,
            "method": payload.get("verificationMethod", "code"),
            "destination": email,
            "expiresInSeconds": 600,
        }

    return {
        "success": True,
        "user": user,
        "session": {
            "accessToken": access_token,
            "refreshToken": refresh_token,
            "expiresAt": _now() + ACCESS_TTL_SECONDS,
            "rememberSession": bool(payload.get("rememberSession", True)),
        },
        "requiresEmailVerification": provider == "email",
        "verification": verification,
    }


def verify_email(payload: Dict[str, Any]) -> Dict[str, Any]:
    if payload.get("code") != "482731":
        raise ValueError("Invalid verification code.")
    return {
        "success": True,
        "verified": True,
        "verifiedAt": _now(),
    }


def refresh_session(payload: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_required(payload, ["refreshToken", "email", "provider", "userId"])
    return {
        "success": True,
        "session": {
          "accessToken": _encode_jwt(
              {
                  "sub": payload["userId"],
                  "email": payload["email"],
                  "provider": payload["provider"],
                  "scope": "workspace:write deployment:write",
              },
              ACCESS_TTL_SECONDS,
          ),
          "refreshToken": payload["refreshToken"],
          "expiresAt": _now() + ACCESS_TTL_SECONDS,
        },
    }
