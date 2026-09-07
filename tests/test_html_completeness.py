"""Tests for MNC production HTML finalization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from services.html_completeness import finalize_production_html, validate_production_html


class TestHtmlCompleteness(unittest.TestCase):
    def test_truncated_html_is_repaired(self):
        broken = '<html><head><title>T</title></head><body><section id="hero"><button class="btn'
        html = finalize_production_html(
            broken,
            project={"appName": "Lumière Salon", "organization": {"phone": "+91 98765 43210"}},
            tenant_config={"vertical": "beauty", "businessConfiguration": {"address": "Indiranagar, Bengaluru"}},
            runtime_base="https://cdn.example/runtime",
            live_url="https://cdn.example/live/app/index.html",
        )
        self.assertIn("</html>", html.lower())
        self.assertIn('id="reviews"', html)
        self.assertIn('id="faq"', html)
        self.assertIn('id="contact"', html)
        self.assertIn('id="legal"', html)
        self.assertNotIn("preview-runtime-loader", html.lower())

    def test_api_key_in_html_fails_validation(self):
        html = "<html><body>window.__ZAPPORA_PRODUCTION_CONFIG__ = { apiKey: 'secret' }</body></html>"
        issues, _ = validate_production_html(html)
        self.assertTrue(any("api key" in i.lower() for i in issues))


if __name__ == "__main__":
    unittest.main()
