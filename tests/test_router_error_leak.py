"""Unhandled route errors must not return internal/AWS error text to the browser."""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from botocore.exceptions import ClientError  # noqa: E402

import router  # noqa: E402

_AWS_MSG = "One or more parameter values were invalid: Missing the key user_id in the item"


def _boom(event, context):
    raise ClientError({"Error": {"Code": "ValidationException", "Message": _AWS_MSG}}, "PutItem")


class TestRouterErrorLeak(unittest.TestCase):
    def test_500_hides_aws_message(self):
        router.register("POST", "/unit-test/boom", _boom)
        event = {"requestContext": {"http": {"method": "POST"}}, "rawPath": "/unit-test/boom", "headers": {}}
        with patch("services.metrics_service.emit_request_metric"):
            res = router.dispatch(event, None, service="unit")
        self.assertEqual(res["statusCode"], 500)
        self.assertNotIn("Missing the key", res["body"])
        self.assertNotIn("ValidationException", res["body"])
        self.assertIn("error", json.loads(res["body"]))


if __name__ == "__main__":
    unittest.main()
