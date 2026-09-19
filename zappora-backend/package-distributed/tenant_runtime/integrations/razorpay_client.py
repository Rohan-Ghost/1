"""Razorpay integration — TEST MODE ONLY for dev/staging (no live charges)."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "") or RAZORPAY_KEY_SECRET
# Default test — block live keys unless explicitly RAZORPAY_MODE=live
RAZORPAY_MODE = os.environ.get("RAZORPAY_MODE", "test").lower()


def is_test_mode() -> bool:
    return RAZORPAY_MODE != "live"


def is_configured() -> bool:
    return bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)


def effective_key_id() -> str:
    if RAZORPAY_KEY_ID:
        if is_test_mode() and RAZORPAY_KEY_ID.startswith("rzp_live_"):
            logger.warning("Live Razorpay key blocked — using test placeholder (set RAZORPAY_MODE=live to override)")
            return "rzp_test_devmode"
        return RAZORPAY_KEY_ID
    return "rzp_test_devmode"


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> bool:
    if is_test_mode() and str(payment_id).startswith("pay_test_") and str(signature).startswith("test_sig_"):
        return True
    if not RAZORPAY_KEY_SECRET or not signature:
        return False
    payload = f"{order_id}|{payment_id}"
    digest = hmac.new(RAZORPAY_KEY_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def verify_webhook_signature(body: bytes, signature: str) -> bool:
    if is_test_mode() and signature == "test_webhook_sig":
        return True
    secret = RAZORPAY_WEBHOOK_SECRET
    if not secret or not signature:
        return False
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def _mock_test_order(amount_paise: int, currency: str, receipt: str, notes: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    order_id = f"order_test_{secrets.token_hex(10)}"
    return {
        "orderId": order_id,
        "amount": amount_paise,
        "currency": currency,
        "receipt": receipt,
        "status": "created",
        "keyId": effective_key_id(),
        "provider": "razorpay",
        "mode": "test",
        "mock": True,
        "notes": notes or {},
    }


def create_order(
    *,
    amount_paise: int,
    currency: str = "INR",
    receipt: str,
    notes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if amount_paise <= 0:
        raise ValueError("amount must be positive (paise).")

    if is_test_mode():
        if RAZORPAY_KEY_ID.startswith("rzp_live_"):
            raise RuntimeError("Live Razorpay keys are blocked while RAZORPAY_MODE=test.")
        if not is_configured() or not RAZORPAY_KEY_ID.startswith("rzp_test_"):
            logger.info("Razorpay test mock order (no test API keys configured)")
            return _mock_test_order(amount_paise, currency, receipt, notes)

    import razorpay

    client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
    payload: Dict[str, Any] = {
        "amount": amount_paise,
        "currency": currency,
        "receipt": receipt[:40],
        "payment_capture": 1,
    }
    if notes:
        payload["notes"] = {str(k): str(v)[:256] for k, v in notes.items()}

    try:
        order = client.order.create(payload)
    except Exception as exc:
        if is_test_mode():
            logger.warning("Razorpay API failed in test mode — using mock order: %s", exc)
            return _mock_test_order(amount_paise, currency, receipt, notes)
        raise RuntimeError(f"Razorpay order creation failed: {exc}") from exc

    return {
        "orderId": order["id"],
        "amount": int(order.get("amount") or amount_paise),
        "currency": order.get("currency") or currency,
        "receipt": order.get("receipt") or receipt,
        "status": order.get("status", "created"),
        "keyId": effective_key_id(),
        "provider": "razorpay",
        "mode": "test" if is_test_mode() else "live",
        "mock": False,
    }


def build_receipt(tenant_id: str) -> str:
    return f"rcpt_{tenant_id[:8]}_{secrets.token_hex(4)}"


def parse_webhook_event(body: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    event_type = body.get("event") or ""
    payment = ((body.get("payload") or {}).get("payment") or {}).get("entity") or {}
    return event_type, payment
