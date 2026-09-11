import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "zappora-backend"))

from sf2.agents.swarm import _normalize_security_approval


class TestSecurityApproval(unittest.TestCase):
    def test_mfa_only_blocker_downgraded_for_launch_zone_a(self):
        data = {
            "passed": True,
            "score": 55,
            "approved": False,
            "issues": [
                {
                    "severity": "high",
                    "finding": "MFA is disabled on Cognito authentication",
                    "remediation": "Enable MFA",
                }
            ],
        }
        normalized = _normalize_security_approval(data, compliance_zone="A", plan_tier="launch")
        self.assertTrue(normalized["approved"])


if __name__ == "__main__":
    unittest.main()
