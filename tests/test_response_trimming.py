import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "zappora-backend"))

from sf2.response_trimming import trim_pipeline_response


class TestResponseTrimming(unittest.TestCase):
    def test_large_html_is_omitted(self):
        payload = {
            "success": True,
            "status": "live",
            "liveUrl": "https://example.com/live/app/index.html",
            "ir": {
                "projectId": "app_test",
                "appName": "Salon",
                "vertical": "beauty",
                "platforms": ["web"],
                "productionFrontend": {"html": "x" * 300_000},
                "agentReview": {
                    "security": {"passed": True, "issues": []},
                    "frontend": {"html": "y" * 200_000},
                },
            },
        }
        trimmed = trim_pipeline_response(payload)
        encoded = json.dumps(trimmed).encode("utf-8")
        self.assertLess(len(encoded), 260_000)
        self.assertNotIn("x" * 1000, encoded.decode("utf-8"))

    def test_agent_review_is_summarized(self):
        payload = {
            "success": False,
            "error": "blocked",
            "agentReview": {
                "phases": ["security"],
                "security": {
                    "passed": False,
                    "issues": [{"severity": "critical", "finding": "bad csp"}],
                    "sanitizedHtml": "z" * 50_000,
                },
            },
        }
        trimmed = trim_pipeline_response(payload)
        encoded = json.dumps(trimmed).encode("utf-8")
        self.assertLess(len(encoded), 260_000)
        self.assertNotIn("z" * 1000, encoded.decode("utf-8"))

    def test_s3_artifact_urls_are_preserved(self):
        payload = {
            "success": True,
            "artifacts": {
                "expoSourceZipUrl": "s3://zappora-previews-prod-sf1/artifacts/app_test/mobile/abc-expo-source.zip",
            },
        }
        trimmed = trim_pipeline_response(payload)
        self.assertTrue(trimmed["artifacts"]["expoSourceZipUrl"].startswith("s3://"))


if __name__ == "__main__":
    unittest.main()
