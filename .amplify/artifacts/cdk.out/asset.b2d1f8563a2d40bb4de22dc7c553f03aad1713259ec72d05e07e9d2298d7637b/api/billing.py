import datetime as dt
import uuid
from typing import Any, Dict

from services.plans_catalog import get_plan, normalize_plan_id


SUPPORTED_PAYMENT_METHODS = {"Stripe", "Razorpay", "UPI", "Google Pay", "Apple Pay", "Cards"}


def _require(payload: Dict[str, Any], fields) -> None:
    missing = [field for field in fields if not payload.get(field)]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")


def activate_trial(payload: Dict[str, Any]) -> Dict[str, Any]:
    _require(payload, ["planId", "paymentMethod"])
    payment_method = payload["paymentMethod"]
    if payment_method not in SUPPORTED_PAYMENT_METHODS:
        raise ValueError("Unsupported payment method.")

    plan = get_plan(payload["planId"])
    if not plan:
        raise ValueError("Unknown subscription plan.")

    activated_at = dt.datetime.utcnow()
    trial_days = int(payload.get("trialDays", plan.get("trial_days", 14)))
    next_billing_date = activated_at + dt.timedelta(days=trial_days)
    amount_inr = plan["amount"] // 100

    return {
        "success": True,
        "subscription": {
            "subscriptionId": f"sub_{uuid.uuid4().hex[:12]}",
            "status": "trialing",
            "planId": plan["plan_id"],
            "planName": plan["plan_name"],
            "amount": plan["amount"],
            "currency": plan.get("currency", "INR"),
            "monthlyPrice": amount_inr,
            "billingPeriod": plan.get("billing_period", "monthly"),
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


def create_payment(user_id: str, plan_payload: Dict[str, Any]) -> Dict[str, Any]:
    _require(plan_payload, ["planId"])
    plan = get_plan(plan_payload["planId"])
    if not plan:
        raise ValueError("Unknown subscription plan.")

    return {
        "success": True,
        "payment": {
            "paymentId": f"pay_{uuid.uuid4().hex[:12]}",
            "userId": user_id,
            "planId": plan["plan_id"],
            "planName": plan["plan_name"],
            "amount": plan["amount"],
            "currency": plan.get("currency", "INR"),
            "paymentUrl": f"https://payments.zappora.co/checkout/{plan['plan_id']}",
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


def get_plan_quote(plan_id: str) -> Dict[str, Any]:
    plan = get_plan(normalize_plan_id(plan_id))
    if not plan:
        raise ValueError("Unknown subscription plan.")
    return {
        "success": True,
        "plan": {
            "planId": plan["plan_id"],
            "planName": plan["plan_name"],
            "amount": plan["amount"],
            "currency": plan.get("currency", "INR"),
            "billingPeriod": plan.get("billing_period", "monthly"),
            "monthlyPrice": plan["amount"] // 100,
            "trialDays": plan.get("trial_days", 14),
        },
    }
