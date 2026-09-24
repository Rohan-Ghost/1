"""SF1 preview finalize tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from services.preview_html_service import finalize_preview_html, preview_quality_issues


class TestPreviewHtmlService(unittest.TestCase):
    def test_dashboard_placeholders_trigger_clean_finalize(self):
        broken = """<!DOCTYPE html><html><head><title>T</title></head><body>
        <section id="hero"><h1>Salon</h1></section>
        <section><h2>Your Dashboard</h2><p>Monthly Revenue</p>
        <div>{{customer}} — {{serviceName}} — {{status}}</div></section>
        </body></html>"""
        self.assertIn("mustache_placeholders", preview_quality_issues(broken))
        out = finalize_preview_html(
            broken,
            project={"appName": "salonTEST", "color": "#8a3293", "businessCategory": "Beauty & Wellness"},
            preview_url="https://d1m9w6nt5ms7rk.cloudfront.net/previews/test.html",
            runtime_config={
                "appName": "salonTEST",
                "color": "#8a3293",
                "businessConfiguration": {"businessName": "salonTEST", "businessCategory": "Beauty & Wellness"},
            },
        )
        self.assertIn("zappora-preview-runtime", out)
        self.assertNotIn("{{customer}}", out)
        self.assertNotIn("Your Dashboard", out)


if __name__ == "__main__":
    unittest.main()
