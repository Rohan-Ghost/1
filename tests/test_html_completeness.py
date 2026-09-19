"""Tests for MNC production HTML finalization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from services.html_completeness import (
    apply_business_branding,
    build_backend_security_summary,
    detect_script_pii_leaks,
    finalize_production_html,
    inject_security_headers,
    repair_script_corruption,
    sanitize_production_html,
    validate_production_html,
    _repair_truncated_tail,
    _strip_dashboard_widgets,
)
from services.production_vertical_templates import build_vertical_marketing_page, needs_industry_template


class TestHtmlCompleteness(unittest.TestCase):
    def test_thin_bedrock_html_replaced_by_vertical_template(self):
        thin = "<html><head><title>X</title></head><body><h1>ZARY-SF-V2</h1><section id='pricing'><h2>Plans</h2></section></body></html>"
        need, reasons = needs_industry_template(thin)
        self.assertTrue(need)
        self.assertIn("missing_hero", reasons)
        html = finalize_production_html(
            thin,
            project={"appName": "ZARY-SF-V2", "businessCategory": "Beauty & Wellness", "color": "#8a3293"},
            tenant_config={"vertical": "beauty"},
            runtime_base="https://cdn.example/runtime",
        )
        self.assertIn('id="hero"', html)
        self.assertIn('id="services"', html)
        self.assertIn("cdn.tailwindcss.com", html)
        self.assertIn("data-zp-action=\"book\"", html)

    def test_vertical_template_covers_fitness(self):
        html = build_vertical_marketing_page(
            {"appName": "FitZone", "category": "Fitness", "brandColor": "#059669", "city": "Mumbai"}
        )
        self.assertIn("Book a session", html)
        self.assertIn('id="services"', html)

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

    def test_phone_branding_does_not_touch_tailwind_config(self):
        html = """<html><head><script>
        tailwind.config = { theme: { extend: { colors: { brand: '#2563eb' } } } };
        </script></head><body>
        <section id="contact"><a href="tel:+919876543210">Call</a></section>
        </body></html>"""
        branded = apply_business_branding(
            html,
            {"appName": "TEST100926", "phone": "+918668545216", "address": "Karvenagar, Pune"},
        )
        self.assertIn("tailwind.config = { theme:", branded)
        self.assertNotIn("+918668545216theme", branded)
        self.assertIn("+918668545216", branded)

    def test_repair_script_corruption(self):
        broken = "<script>tailwind.config = {+918668545216theme: { extend: {} } };</script>"
        fixed = repair_script_corruption(broken)
        self.assertIn("tailwind.config = { theme:", fixed)
        sample = (
            f"<html><head>{fixed}</head><body>"
            '<section id="reviews"></section><section id="faq"></section>'
            '<section id="contact"></section><footer id="legal"></footer>'
            "</body></html>"
        )
        issues, _ = validate_production_html(sample + ("<!-- padding -->" * 200))
        self.assertFalse(any("tailwind" in issue.lower() for issue in issues))

    def test_broken_tel_link_is_repaired(self):
        html = """<html><body>
        <section id="contact"><a href="tel:+">Call us</a></section>
        </body></html>"""
        finalized = finalize_production_html(
            html,
            project={"appName": "Salon", "organization": {"phone": "+918668545216", "address": "Pune"}},
            tenant_config={},
        )
        self.assertIn('href="tel:+918668545216"', finalized)
        issues, _ = validate_production_html(finalized + ("<!-- pad -->" * 200))
        self.assertFalse(any("tel:" in issue.lower() for issue in issues))

    def test_duplicate_contact_sections_are_deduped(self):
        html = """<html><body>
        <section id="contact"><p>Old</p></section>
        <section id="faq"></section><section id="reviews"></section><footer id="legal"></footer>
        </body></html>"""
        finalized = finalize_production_html(
            html,
            project={"appName": "Salon", "organization": {"phone": "+918668545216", "address": "Pune"}},
            tenant_config={},
        )
        self.assertEqual(finalized.lower().count('id="contact"'), 1)

    def test_json_ld_phone_is_allowed(self):
        html = (
            '<script type="application/ld+json">'
            '{"@type":"BeautySalon","telephone":"+918668545216"}'
            "</script>"
        )
        self.assertEqual(detect_script_pii_leaks(html), [])

    def test_template_literals_are_removed_from_body(self):
        html = """<html><body>
        <div data-zp-item>{{customer}} — {{serviceName}} — {{status}}</div>
        </body></html>"""
        finalized = finalize_production_html(
            html,
            project={"appName": "Salon", "organization": {"phone": "+91 90000 00001", "address": "Pune"}},
            tenant_config={},
        )
        self.assertNotIn("{{customer}}", finalized)
        self.assertIn("No bookings yet", finalized)

    def test_dashboard_region_is_stripped(self):
        html = """<html><body>
        <section data-zp-region="dashboard"><div>{{customer}}</div></section>
        <section id="hero"><h1>Salon</h1></section>
        </body></html>"""
        cleaned = sanitize_production_html(html)
        self.assertNotIn('data-zp-region="dashboard"', cleaned)
        self.assertIn('id="hero"', cleaned)

    def test_security_headers_injected(self):
        html = "<html><head><title>T</title></head><body></body></html>"
        out = inject_security_headers(html)
        self.assertIn("Content-Security-Policy", out)
        self.assertIn("X-Content-Type-Options", out)
        self.assertIn("Referrer-Policy", out)

    def test_backend_security_summary_not_empty(self):
        summary = build_backend_security_summary(
            {"apiUrl": "https://api.example.com", "tenant": {"tenantId": "tenant_test"}},
            {"vertical": "beauty"},
        )
        self.assertIn("apiUrl", summary)
        self.assertIn("auth", summary)
        self.assertNotEqual(summary.strip(), "{}")

    def test_dashboard_widgets_are_stripped(self):
        html = """<html><body>
        <!-- LIVE DASHBOARD WIDGETS -->
        <section class="py-16"><div data-zp-bind="dashboard-bookings-today">24</div></section>
        <section id="hero"><h1>Salon</h1></section>
        </body></html>"""
        cleaned = _strip_dashboard_widgets(html)
        self.assertNotIn("dashboard-bookings-today", cleaned)
        self.assertIn('id="hero"', cleaned)

    def test_truncated_pricing_tail_is_repaired(self):
        broken = """<html><body><section id="pricing"><div class="grid"><div class="card"""
        fixed = _repair_truncated_tail(broken)
        self.assertNotIn('class="card', fixed)
        finalized = finalize_production_html(
            fixed,
            project={"appName": "Salon", "organization": {"phone": "+918668545216", "address": "Pune"}},
            tenant_config={},
        )
        self.assertIn('id="reviews"', finalized)
        self.assertNotIn("bg-brand-950", finalized)


if __name__ == "__main__":
    unittest.main()
