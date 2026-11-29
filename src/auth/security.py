import base64
import json
import time
import hmac
import hashlib
from typing import Dict, Any, Optional
from fastapi import Header, HTTPException

SECRET_KEY = "psxpert_production_secret_key_2026"

def verify_session_token(token: str) -> Dict[str, Any]:
    """Validates a psx_sess_ token and returns the decoded payload."""
    if not token or not token.startswith("psx_sess_"):
        raise HTTPException(status_code=401, detail="Authentication token required or format invalid")

    try:
        raw = token[len("psx_sess_"):]
        parts = raw.split(".")
        if len(parts) != 2:
            raise HTTPException(status_code=401, detail="Malformed session token")

        encoded_payload, signature = parts
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), encoded_payload.encode("utf-8"), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(signature, expected_sig):
            raise HTTPException(status_code=401, detail="Invalid session signature")

        padded = encoded_payload + "=" * ((4 - len(encoded_payload) % 4) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))

        if payload.get("exp", 0) < time.time():
            raise HTTPException(status_code=401, detail="Session expired")

        return payload
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Session validation error: {str(e)}")

def get_current_user_id(authorization: Optional[str] = Header(None)) -> str:
    """FastAPI dependency to extract and verify authenticated user_id from Authorization header."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    token = authorization.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    payload = verify_session_token(token)
    user_id = payload.get("sub") or payload.get("email")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user identity found in token")
    return str(user_id)
