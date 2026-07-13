import datetime as dt
import uuid
from typing import Any, Dict


SUPPORTED_PAYMENT_METHODS = {"Stripe", "Razorpay", "UPI", "Google Pay", "Apple Pay", "Cards"}


def _require(payload: Dict[str, Any], fields) -> None:
    missing = [field for field in fields if not payload.get(field)]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")


def activate_trial(payload: Dict[str, Any]) -> Dict[str, Any]:
    _require(payload, ["planId", "planName", "paymentMethod"])
    payment_method = payload["paymentMethod"]
    if payment_method not in SUPPORTED_PAYMENT_METHODS:
        raise ValueError("Unsupported payment method.")

    activated_at = dt.datetime.utcnow()
    trial_days = int(payload.get("trialDays", 14))
    next_billing_date = activated_at + dt.timedelta(days=trial_days)

    return {
        "success": True,
        "subscription": {
            "subscriptionId": f"sub_{uuid.uuid4().hex[:12]}",
            "status": "trialing",
            "planId": payload["planId"],
            "planName": payload["planName"],
            "trialDays": trial_days,
            "chargeToday": 0,
            "activatedAt": activated_at.isoformat() + "Z",
            "nextBillingDate": next_billing_date.isoformat() + "Z",
            "paymentMethod": payment_method,
            "coupon": payload.get("coupon", ""),
            "promoCode": payload.get("promoCode", ""),
            "gstNumber": payload.get("gstNumber", ""),
            "invoicePreference": payload.get("invoicePreference", "gst-ready"),
        },
    }


def create_payment(user_id: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    _require(plan, ["planId", "planName"])
    return {
        "success": True,
        "payment": {
            "paymentId": f"pay_{uuid.uuid4().hex[:12]}",
            "userId": user_id,
            "planId": plan["planId"],
            "planName": plan["planName"],
            "paymentUrl": f"https://payments.zappora.co/checkout/{plan['planId']}",
        },
    }


def contact_sales(payload: Dict[str, Any]) -> Dict[str, Any]:
    _require(payload, ["name", "email", "company"])
    return {
        "success": True,
        "lead": {
            "leadId": f"lead_{uuid.uuid4().hex[:12]}",
            "name": payload["name"],
            "email": payload["email"],
            "company": payload["company"],
            "message": payload.get("message", ""),
            "status": "queued",
        },
    }
