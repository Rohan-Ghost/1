import base64
import json
import unittest

from tenant_runtime.cognito_tokens import decode_jwt_payload


class CognitoTokensTest(unittest.TestCase):
    def test_decode_jwt_payload_reads_email(self):
        payload = {"email": "owner@example.com", "custom:role": "admin", "sub": "abc"}
        segment = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
        token = f"header.{segment}.sig"
        claims = decode_jwt_payload(token)
        self.assertEqual(claims.get("email"), "owner@example.com")
        self.assertEqual(claims.get("custom:role"), "admin")


if __name__ == "__main__":
    unittest.main()
