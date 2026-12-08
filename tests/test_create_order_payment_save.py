"""create_order must not leak DynamoDB errors when the pending-payment save fails.

All AWS and Razorpay calls are mocked. No real credentials are used.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

from botocore.exceptions import ClientError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from api import create_order  # noqa: E402

_ENV = {
    "RAZORPAY_KEY_ID": "rzp_test_unit",
    "RAZORPAY_KEY_SECRET": "unit-test-secret-not-real",
    "PAYMENTS_TABLE": "zappora-payments",
    "COGNITO_USER_POOL_ID": "us-east-1_unit",
    "COGNITO_REGION": "us-east-1",
    "COGNITO_APP_CLIENT_ID": "unit-client",
}

_PLAN = {"plan_id": "growth", "plan_name": "Growth", "amount": 100000, "currency": "INR"}

_AWS_MESSAGE = "One or more parameter values were invalid: Missing the key pk in the item"


def _event() -> dict:
    return {
        "httpMethod": "POST",
        "headers": {"Authorization": "Bearer unit-token"},
        "body": json.dumps({"planId": "growth"}),
    }


class TestCreateOrderPaymentSave(unittest.TestCase):
    """Property 3: write failures do not leak AWS errors."""

    def test_dynamodb_client_error_is_hidden_and_order_returned(self) -> None:
        error = ClientError({"Error": {"Code": "ValidationException", "Message": _AWS_MESSAGE}}, "PutItem")
        order = {"id": "order_unit_1", "amount": 100000, "currency": "INR"}
        with patch.dict(create_order.ENV, _ENV, clear=True), \
             patch.object(create_order, "_validate_token", return_value={"sub": "user_1"}), \
             patch.object(create_order, "_resolve_plan", return_value=_PLAN), \
             patch.object(create_order, "_create_razorpay_order", return_value=order), \
             patch.object(create_order, "put_payment", side_effect=error):
            result = create_order.lambda_handler(_event(), None)

        self.assertEqual(result["statusCode"], 200)
        body = result["body"]
        self.assertNotIn("ValidationException", body)
        self.assertNotIn("Missing the key", body)
        self.assertEqual(json.loads(body)["order_id"], "order_unit_1")


if __name__ == "__main__":
    unittest.main()
